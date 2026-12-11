#!/usr/bin/env python3
"""
Peer Account Registration & Token Billing Service
Facilitates user onboarding for connected mesh peers and handles token billing,
credit balances, and usage ledger transactions.
"""

import hashlib
import json
import os
import re
import secrets
import sqlite3
import time
import uuid
from contextlib import contextmanager
from typing import Dict, List, Optional


EMAIL_EXISTS_MESSAGE = "You already have an account \u2014 sign in with your passkey."


class EmailAlreadyRegisteredError(ValueError):
    """Raised when a registration uses an email that belongs to another account.

    Subclasses ValueError so existing callers that catch ValueError keep working,
    and so the raw sqlite IntegrityError never reaches a user.
    """

    code = "email_exists"

    def __init__(self, message: str = EMAIL_EXISTS_MESSAGE):
        super().__init__(message)


class ArenaBillingError(ValueError):
    """A Brain Arena duel could not be billed to the signed-in account.

    ``status`` is the HTTP status the server should answer with and ``code`` a
    stable machine-readable reason.
    """

    def __init__(self, code: str, message: str, status: int = 400, **extra):
        super().__init__(message)
        self.code = code
        self.message = message
        self.status = status
        self.extra = extra


class PeerAccountRegistry:
    DEFAULT_INITIAL_TOKENS = 10
    DEFAULT_INITIAL_CREDIT_USD = 0.10
    SESSION_TTL_SECONDS = 30 * 24 * 3600
    SIDES = ("A", "B", "C", "D")

    def __init__(self, db_path: Optional[str] = None):
        if db_path is None:
            data_dir = (
                os.environ.get("TINCAN_DATA_DIR")
                or os.environ.get("RAILWAY_VOLUME_MOUNT_PATH")
                or os.path.dirname(os.path.abspath(__file__))
            )
            os.makedirs(data_dir, exist_ok=True)
            db_path = os.path.join(data_dir, "peer_accounts.db")
        self.db_path = db_path
        self._init_db()

    @contextmanager
    def _connect(self, **kwargs):
        conn = sqlite3.connect(self.db_path, **kwargs)
        try:
            with conn:
                yield conn
        finally:
            conn.close()

    def _init_db(self):
        with self._connect() as conn:
            cursor = conn.cursor()
            cursor.execute("PRAGMA journal_mode=WAL;")
            cursor.execute("PRAGMA synchronous=NORMAL;")
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS accounts (
                    peer_id TEXT PRIMARY KEY,
                    full_name TEXT NOT NULL,
                    phone_number TEXT NOT NULL,
                    email TEXT NOT NULL UNIQUE,
                    created_at REAL NOT NULL,
                    status TEXT DEFAULT 'active',
                    token_balance INTEGER DEFAULT 10,
                    credit_balance_usd REAL DEFAULT 0.10,
                    total_tokens_used INTEGER DEFAULT 0,
                    total_billed_usd REAL DEFAULT 0.0
                )
                """
            )
            # Ensure columns exist if schema previously existed
            cursor.execute("PRAGMA table_info(accounts)")
            columns = [col[1] for col in cursor.fetchall()]
            if "token_balance" not in columns:
                cursor.execute("ALTER TABLE accounts ADD COLUMN token_balance INTEGER DEFAULT 10")
            if "credit_balance_usd" not in columns:
                cursor.execute("ALTER TABLE accounts ADD COLUMN credit_balance_usd REAL DEFAULT 0.10")
            if "total_tokens_used" not in columns:
                cursor.execute("ALTER TABLE accounts ADD COLUMN total_tokens_used INTEGER DEFAULT 0")
            if "total_billed_usd" not in columns:
                cursor.execute("ALTER TABLE accounts ADD COLUMN total_billed_usd REAL DEFAULT 0.0")
            if "username" not in columns:
                cursor.execute("ALTER TABLE accounts ADD COLUMN username TEXT DEFAULT ''")
            if "role" not in columns:
                cursor.execute("ALTER TABLE accounts ADD COLUMN role TEXT DEFAULT 'Researcher / Student'")
            if "consent_pii" not in columns:
                cursor.execute("ALTER TABLE accounts ADD COLUMN consent_pii INTEGER DEFAULT 1")
            if "consent_timestamp" not in columns:
                cursor.execute("ALTER TABLE accounts ADD COLUMN consent_timestamp REAL DEFAULT 0.0")
            if "role_tier" not in columns:
                cursor.execute("ALTER TABLE accounts ADD COLUMN role_tier TEXT DEFAULT 'free'")

            # Persistent runtime economy controls (admin-adjustable dials & kill switches)
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS economy_settings (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL,
                    updated_at REAL NOT NULL
                )
                """
            )

            # Extra devices (browser peer_ids) signed in to an account. The account's
            # own peer_id stays the primary key of `accounts`, so existing lookups,
            # ledgers and Stripe metadata keep working unchanged. Additive and
            # idempotent: safe to run against the existing /data volume DB.
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS account_peer_links (
                    peer_id TEXT PRIMARY KEY,
                    account_peer_id TEXT NOT NULL,
                    linked_at REAL NOT NULL,
                    linked_via TEXT NOT NULL DEFAULT ''
                )
                """
            )
            cursor.execute(
                "CREATE INDEX IF NOT EXISTS idx_peer_links_account ON account_peer_links(account_peer_id)"
            )

            # Desktop window layout per browser peer and viewport (wide / narrow).
            # Lives in the account DB so a redeploy restores it with the rest of
            # the SQLite snapshot, independent of the container's local disk.
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS desktop_states (
                    peer_id TEXT NOT NULL,
                    viewport TEXT NOT NULL,
                    state_json TEXT NOT NULL,
                    updated_at REAL NOT NULL,
                    PRIMARY KEY (peer_id, viewport)
                )
                """
            )

            # Idempotency log for every credit (purchase, ad reward, admin grant).
            # ref is unique, so one payment or one ad view can only ever credit once.
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS credit_events (
                    ref TEXT PRIMARY KEY,
                    peer_id TEXT NOT NULL,
                    kind TEXT NOT NULL,
                    tokens INTEGER NOT NULL,
                    amount_usd REAL NOT NULL,
                    timestamp REAL NOT NULL
                )
                """
            )

            # Ledger table for token audit transactions
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS token_ledger (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    peer_id TEXT NOT NULL,
                    prompt_tokens INTEGER NOT NULL,
                    completion_tokens INTEGER NOT NULL,
                    total_tokens INTEGER NOT NULL,
                    cost_usd REAL NOT NULL,
                    model TEXT NOT NULL,
                    timestamp REAL NOT NULL,
                    note TEXT DEFAULT '',
                    FOREIGN KEY(peer_id) REFERENCES accounts(peer_id)
                )
                """
            )
            # Server-side sign-in sessions (token is only ever stored hashed).
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS account_sessions (
                    session_hash TEXT PRIMARY KEY,
                    account_peer_id TEXT NOT NULL,
                    created_at REAL NOT NULL,
                    expires_at REAL NOT NULL,
                    last_seen_at REAL NOT NULL,
                    revoked INTEGER NOT NULL DEFAULT 0
                )
                """
            )
            # Brain Arena matches: who paid, which two models, and what each side cost.
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS arena_matches (
                    match_id TEXT PRIMARY KEY,
                    account_peer_id TEXT NOT NULL,
                    model_a TEXT NOT NULL,
                    model_b TEXT NOT NULL,
                    prompt_preview TEXT NOT NULL DEFAULT '',
                    created_at REAL NOT NULL,
                    status TEXT NOT NULL DEFAULT 'open',
                    tokens_a INTEGER,
                    cost_a_usd REAL,
                    tokens_b INTEGER,
                    cost_b_usd REAL,
                    total_tokens INTEGER NOT NULL DEFAULT 0,
                    total_cost_usd REAL NOT NULL DEFAULT 0,
                    winner_side TEXT,
                    winner_alias TEXT,
                    voted_at REAL,
                    vote_feedback TEXT NOT NULL DEFAULT '',
                    FOREIGN KEY(account_peer_id) REFERENCES accounts(peer_id)
                )
                """
            )
            # token_ledger tags: kind ('chat' | 'arena'), the arena match and side.
            ledger_cols = {r[1] for r in cursor.execute("PRAGMA table_info(token_ledger)").fetchall()}
            for col, ddl in (
                ("kind", "ALTER TABLE token_ledger ADD COLUMN kind TEXT NOT NULL DEFAULT 'chat'"),
                ("match_id", "ALTER TABLE token_ledger ADD COLUMN match_id TEXT NOT NULL DEFAULT ''"),
                ("arena_side", "ALTER TABLE token_ledger ADD COLUMN arena_side TEXT NOT NULL DEFAULT ''"),
            ):
                if col not in ledger_cols:
                    cursor.execute(ddl)
            match_cols = {r[1] for r in cursor.execute("PRAGMA table_info(arena_matches)").fetchall()}
            for col, ddl in (
                ("vote_feedback", "ALTER TABLE arena_matches ADD COLUMN vote_feedback TEXT NOT NULL DEFAULT ''"),
                ("models_json", "ALTER TABLE arena_matches ADD COLUMN models_json TEXT NOT NULL DEFAULT '[]'"),
                ("sides_json", "ALTER TABLE arena_matches ADD COLUMN sides_json TEXT NOT NULL DEFAULT '{}'"),
            ):
                if col not in match_cols:
                    cursor.execute(ddl)
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_token_ledger_match ON token_ledger(match_id)")
            conn.commit()

    @staticmethod
    def validate_email(email: str) -> bool:
        pattern = r"^[\w\.-]+@[\w\.-]+\.\w+$"
        return bool(re.match(pattern, email.strip()))

    @staticmethod
    def validate_phone(phone: str) -> bool:
        cleaned = re.sub(r"[^\d+]", "", phone)
        return len(cleaned) >= 10

    def register_account(
        self,
        peer_id: str,
        full_name: str,
        phone_number: str,
        email: str,
        username: str = "",
        role: str = "Researcher / Student",
        consent_pii: bool = True,
        initial_tokens: int = DEFAULT_INITIAL_TOKENS,
        initial_credit_usd: float = DEFAULT_INITIAL_CREDIT_USD,
    ) -> Dict:
        """Register or update an account for a connected peer with mandatory identity & PII consent."""
        peer_id = (peer_id or "").strip()
        full_name = (full_name or "").strip()
        phone_number = (phone_number or "").strip()
        email = (email or "").strip().lower()
        username = (username or "").strip()
        if not username and full_name:
            username = full_name.split()[0].lower()

        if not peer_id:
            raise ValueError("peer_id is required")
        if not full_name or len(full_name) < 2:
            raise ValueError("Full Name is mandatory (minimum 2 characters)")
        if not username or len(username) < 2:
            raise ValueError("Username is mandatory (minimum 2 characters)")
        if not self.validate_email(email):
            raise ValueError(f"Invalid email address: {email}")
        if not self.validate_phone(phone_number):
            raise ValueError(f"Valid phone number is mandatory (minimum 10 digits): {phone_number}")
        if not consent_pii:
            raise ValueError("PII and operator telemetry consent is mandatory to access TinCan Mesh OS")

        # A device that signed in with a passkey writes to the account it is linked to.
        peer_id = self.resolve_account_peer_id(peer_id)

        now = time.time()
        with self._connect() as conn:
            cursor = conn.cursor()
            owner = cursor.execute(
                "SELECT peer_id FROM accounts WHERE email = ? AND peer_id != ?",
                (email, peer_id),
            ).fetchone()
            if owner:
                raise EmailAlreadyRegisteredError()
            try:
                self._upsert_account(
                    cursor, peer_id, full_name, phone_number, email, username, role,
                    consent_pii, now, initial_tokens, initial_credit_usd,
                )
            except sqlite3.IntegrityError as exc:
                # Lost a race with another signup using the same email.
                if "email" in str(exc).lower():
                    raise EmailAlreadyRegisteredError() from None
                raise ValueError("Could not save this account. Please try again.") from None
            conn.commit()

        return self.get_account_by_peer(peer_id)

    @staticmethod
    def _upsert_account(
        cursor, peer_id, full_name, phone_number, email, username, role,
        consent_pii, now, initial_tokens, initial_credit_usd,
    ):
        cursor.execute(
            """
            INSERT INTO accounts (
                peer_id, full_name, phone_number, email, username, role,
                consent_pii, consent_timestamp, created_at, status,
                token_balance, credit_balance_usd, total_tokens_used, total_billed_usd
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'active', ?, ?, 0, 0.0)
            ON CONFLICT(peer_id) DO UPDATE SET
                full_name=excluded.full_name,
                phone_number=excluded.phone_number,
                email=excluded.email,
                username=excluded.username,
                role=excluded.role,
                consent_pii=excluded.consent_pii,
                consent_timestamp=excluded.consent_timestamp,
                created_at=excluded.created_at
            """,
            (
                peer_id, full_name, phone_number, email, username, role,
                1 if consent_pii else 0, now, now, initial_tokens, initial_credit_usd
            ),
        )

    # ------------------------------------------------------------------ peers
    def resolve_account_peer_id(self, peer_id: str) -> str:
        """Map a device peer_id to the primary peer_id of the account it belongs to.

        A linked device (signed in with a passkey) resolves to its account; any
        other peer_id resolves to itself, so existing lookups are unchanged.
        """
        peer_id = (peer_id or "").strip()
        if not peer_id:
            return peer_id
        with self._connect() as conn:
            row = conn.execute(
                "SELECT account_peer_id FROM account_peer_links WHERE peer_id = ?", (peer_id,)
            ).fetchone()
        return row[0] if row else peer_id

    def link_peer(self, peer_id: str, account_peer_id: str, via: str = "passkey") -> Dict:
        """Link a device peer_id to an existing account (multiple devices per account)."""
        peer_id = (peer_id or "").strip()
        account_peer_id = self.resolve_account_peer_id(account_peer_id)
        if not peer_id:
            raise ValueError("peer_id is required")
        with self._connect() as conn:
            if not conn.execute("SELECT 1 FROM accounts WHERE peer_id = ?", (account_peer_id,)).fetchone():
                raise ValueError("Account not found")
            if peer_id != account_peer_id:
                conn.execute(
                    """
                    INSERT INTO account_peer_links (peer_id, account_peer_id, linked_at, linked_via)
                    VALUES (?, ?, ?, ?)
                    ON CONFLICT(peer_id) DO UPDATE SET
                        account_peer_id=excluded.account_peer_id,
                        linked_at=excluded.linked_at,
                        linked_via=excluded.linked_via
                    """,
                    (peer_id, account_peer_id, time.time(), via),
                )
                conn.commit()
        return self.get_account_by_peer(account_peer_id)

    def list_linked_peers(self, account_peer_id: str) -> List[str]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT peer_id FROM account_peer_links WHERE account_peer_id = ? ORDER BY linked_at",
                (account_peer_id.strip(),),
            ).fetchall()
        return [r[0] for r in rows]

    def get_account_by_email(self, email: str) -> Optional[Dict]:
        email = (email or "").strip().lower()
        if not email:
            return None
        with self._connect() as conn:
            conn.row_factory = sqlite3.Row
            row = conn.execute("SELECT * FROM accounts WHERE email = ?", (email,)).fetchone()
            return dict(row) if row else None

    def get_account_by_peer(self, peer_id: str) -> Optional[Dict]:
        peer_id = self.resolve_account_peer_id(peer_id)
        with self._connect() as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM accounts WHERE peer_id = ?", (peer_id,))
            row = cursor.fetchone()
            return dict(row) if row else None

    def list_accounts(self) -> List[Dict]:
        with self._connect() as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM accounts ORDER BY created_at DESC")
            return [dict(row) for row in cursor.fetchall()]

    VALID_ROLE_TIERS = ("free", "student", "builder", "admin", "sponsor")

    def set_role_tier(self, peer_id: str, role_tier: str) -> Dict:
        """Assign a formal RBAC role tier to an existing peer account."""
        tier = (role_tier or "").strip().lower()
        if tier not in self.VALID_ROLE_TIERS:
            raise ValueError(f"Invalid role_tier '{role_tier}'. Choose one of {self.VALID_ROLE_TIERS}.")
        peer_id = self.resolve_account_peer_id(peer_id)
        account = self.get_account_by_peer(peer_id)
        if not account:
            raise ValueError(f"Account for peer '{peer_id}' not found.")
        with self._connect() as conn:
            conn.execute(
                "UPDATE accounts SET role_tier = ? WHERE peer_id = ?",
                (tier, peer_id),
            )
            conn.commit()
        return self.get_account_by_peer(peer_id)

    def get_desktop_state(self, peer_id: str, viewport: str) -> Optional[Dict]:
        """Return the saved desktop layout for one peer and viewport."""
        from iot_federated_agent_memory.desktop_state import normalize_peer_id, normalize_viewport

        peer = normalize_peer_id(peer_id)
        view = normalize_viewport(viewport)
        with self._connect() as conn:
            row = conn.execute(
                "SELECT state_json, updated_at FROM desktop_states WHERE peer_id = ? AND viewport = ?",
                (peer, view),
            ).fetchone()
        if not row:
            return None
        try:
            state = json.loads(row[0])
        except (TypeError, json.JSONDecodeError):
            return None
        if isinstance(state, dict):
            state["updatedAt"] = row[1]
        return state

    def save_desktop_state(self, peer_id: str, viewport: str, state: Dict) -> Dict:
        """Upsert a normalized desktop layout for one peer and viewport."""
        from iot_federated_agent_memory.desktop_state import (
            normalize_desktop_state,
            normalize_peer_id,
            normalize_viewport,
        )

        peer = normalize_peer_id(peer_id)
        view = normalize_viewport(viewport)
        clean = normalize_desktop_state(state)
        payload = json.dumps(clean, separators=(",", ":"))
        now = time.time()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO desktop_states (peer_id, viewport, state_json, updated_at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(peer_id, viewport) DO UPDATE SET
                    state_json = excluded.state_json,
                    updated_at = excluded.updated_at
                """,
                (peer, view, payload, now),
            )
            conn.commit()
        clean["updatedAt"] = now
        return clean

    def get_economy_setting(self, key: str, default: Optional[str] = None) -> Optional[str]:
        """Read a persisted admin economy setting by key."""
        with self._connect() as conn:
            row = conn.execute(
                "SELECT value FROM economy_settings WHERE key = ?",
                (str(key),),
            ).fetchone()
            return str(row[0]) if row else default

    def set_economy_setting(self, key: str, value: object) -> str:
        """Persist an admin economy setting by key."""
        str_val = str(value)
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO economy_settings (key, value, updated_at)
                VALUES (?, ?, ?)
                ON CONFLICT(key) DO UPDATE SET
                    value = excluded.value,
                    updated_at = excluded.updated_at
                """,
                (str(key), str_val, time.time()),
            )
            conn.commit()
        return str_val

    def get_global_audit_ledger(self, limit: int = 50) -> List[Dict]:
        """Return cross-peer token ledger rows joined with peer role_tier for admin audit."""
        lim = max(1, min(200, int(limit)))
        with self._connect() as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                """
                SELECT tl.*, COALESCE(a.role_tier, 'free') AS role_tier, COALESCE(a.username, '') AS username
                FROM token_ledger tl
                LEFT JOIN accounts a ON a.peer_id = tl.peer_id
                ORDER BY tl.timestamp DESC
                LIMIT ?
                """,
                (lim,),
            ).fetchall()
            return [dict(r) for r in rows]

    def get_stripe_revenue_summary(self, days: int = 30) -> Dict:
        """Summarize Stripe credit pack revenue and net margin over the last N days."""
        since_ts = time.time() - (max(1, int(days)) * 86400)
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT COUNT(*) AS cnt, COALESCE(SUM(amount_usd), 0.0) AS gross_usd,
                       COALESCE(SUM(tokens), 0) AS total_tokens,
                       MAX(timestamp) AS last_ts
                FROM credit_events
                WHERE kind = 'purchase' AND timestamp >= ?
                """,
                (since_ts,),
            ).fetchone()
            cnt = int(row[0] or 0) if row else 0
            gross = float(row[1] or 0.0) if row else 0.0
            total_toks = int(row[2] or 0) if row else 0
            last_ts = float(row[3] or 0.0) if (row and row[3]) else 0.0
            stripe_fees = round((gross * 0.029) + (cnt * 0.30), 4) if cnt > 0 else 0.0
            net_after_stripe = round(max(0.0, gross - stripe_fees), 4)
            return {
                "days": int(days),
                "purchase_count": cnt,
                "gross_usd": round(gross, 4),
                "stripe_fees_usd": stripe_fees,
                "net_after_stripe_usd": net_after_stripe,
                "credits_sold": total_toks,
                "last_purchase_at": last_ts,
            }

    def top_up_credits(self, peer_id: str, amount_usd: float = 0.0, tokens: int = 0) -> Dict:
        """Top up token balance and/or credit USD for an account."""
        peer_id = self.resolve_account_peer_id(peer_id)
        account = self.get_account_by_peer(peer_id)
        if not account:
            raise ValueError(f"Account for peer '{peer_id}' not found. Please register first.")

        with self._connect() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                UPDATE accounts
                SET token_balance = token_balance + ?,
                    credit_balance_usd = credit_balance_usd + ?
                WHERE peer_id = ?
                """,
                (max(0, tokens), max(0.0, amount_usd), peer_id),
            )
            conn.commit()

        return self.get_account_by_peer(peer_id)

    def credit_once(self, ref: str, peer_id: str, kind: str, tokens: int, amount_usd: float = 0.0) -> Dict:
        """Credit an account exactly once per server-verified ref (Stripe session id, ad view token).

        Returns {"applied": bool, "account": dict}. applied is False when the ref was already credited.
        """
        peer_id = self.resolve_account_peer_id(peer_id)
        if not self.get_account_by_peer(peer_id):
            raise ValueError(f"Account for peer '{peer_id}' not found. Please register first.")
        with self._connect() as conn:
            cursor = conn.cursor()
            try:
                cursor.execute(
                    "INSERT INTO credit_events (ref, peer_id, kind, tokens, amount_usd, timestamp) VALUES (?, ?, ?, ?, ?, ?)",
                    (ref, peer_id, kind, max(0, int(tokens)), max(0.0, float(amount_usd)), time.time()),
                )
            except sqlite3.IntegrityError:
                return {"applied": False, "account": self.get_account_by_peer(peer_id)}
            cursor.execute(
                "UPDATE accounts SET token_balance = token_balance + ?, credit_balance_usd = credit_balance_usd + ? WHERE peer_id = ?",
                (max(0, int(tokens)), max(0.0, float(amount_usd)), peer_id),
            )
            conn.commit()
        return {"applied": True, "account": self.get_account_by_peer(peer_id)}

    def count_credit_events(self, peer_id: str, kind: str, since_ts: float) -> int:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT COUNT(*) FROM credit_events WHERE peer_id = ? AND kind = ? AND timestamp >= ?",
                (self.resolve_account_peer_id(peer_id), kind, since_ts),
            ).fetchone()
        return int(row[0]) if row else 0

    def bill_tokens(
        self,
        peer_id: str,
        prompt_tokens: int,
        completion_tokens: int,
        total_tokens: int,
        cost_usd: float,
        model: str,
        allow_overage: bool = True,
        arena_match_id: Optional[str] = None,
        arena_side: Optional[str] = None,
        markup_multiplier: float = 1.0,
    ) -> Dict:
        """Bill a peer account for AI model token consumption.

        With ``arena_match_id``/``arena_side`` this is one side of a Brain Arena
        duel: it is charged to that match's (signed-in) account only, never
        auto-provisioned, tagged ``kind='arena'`` in token_ledger with both
        models and the match id, and the side's cost is stored on the match.
        """
        mult = max(1.0, min(2.0, float(markup_multiplier or 1.0)))
        billed_cost_usd = round(max(0.0, float(cost_usd or 0.0) * mult), 6)
        if arena_match_id:
            return self.bill_arena_side(
                account_peer_id=peer_id, match_id=arena_match_id, side=arena_side or "",
                model=model, prompt_tokens=prompt_tokens, completion_tokens=completion_tokens,
                total_tokens=total_tokens, cost_usd=billed_cost_usd,
            )
        peer_id = self.resolve_account_peer_id(peer_id)
        account = self.get_account_by_peer(peer_id)
        if not account:
            # Auto-provision temporary guest billing account if unregistered
            account = self.register_account(
                peer_id=peer_id,
                full_name=f"Peer ({peer_id[:8]})",
                phone_number="+10000000000",
                email=f"{peer_id[:12]}@mesh.local",
                initial_tokens=self.DEFAULT_INITIAL_TOKENS,
                initial_credit_usd=self.DEFAULT_INITIAL_CREDIT_USD,
            )

        current_balance = account["token_balance"]
        if not allow_overage and current_balance < total_tokens:
            raise ValueError(
                f"Insufficient tokens: requested {total_tokens} tokens, but balance is {current_balance}."
            )

        new_balance = max(0, current_balance - total_tokens)
        new_credit_usd = max(0.0, round(account["credit_balance_usd"] - billed_cost_usd, 6))
        new_total_tokens = account["total_tokens_used"] + total_tokens
        new_total_billed = round(account["total_billed_usd"] + billed_cost_usd, 6)
        now = time.time()

        with self._connect() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                UPDATE accounts
                SET token_balance = ?,
                    credit_balance_usd = ?,
                    total_tokens_used = ?,
                    total_billed_usd = ?
                WHERE peer_id = ?
                """,
                (new_balance, new_credit_usd, new_total_tokens, new_total_billed, peer_id),
            )
            cursor.execute(
                """
                INSERT INTO token_ledger (
                    peer_id, prompt_tokens, completion_tokens, total_tokens,
                    cost_usd, model, timestamp
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (peer_id, prompt_tokens, completion_tokens, total_tokens, billed_cost_usd, model, now),
            )
            conn.commit()

        return {
            "peer_id": peer_id,
            "prompt_tokens": prompt_tokens,
            "completion_tokens": completion_tokens,
            "tokens_billed": total_tokens,
            "cost_usd": billed_cost_usd,
            "upstream_cost_usd": round(max(0.0, float(cost_usd or 0.0)), 6),
            "markup_multiplier": mult,
            "model": model,
            "remaining_token_balance": new_balance,
            "remaining_credit_usd": new_credit_usd,
            "total_tokens_consumed": new_total_tokens,
            "total_billed_usd": new_total_billed,
        }

    # ------------------------------------------------------------------
    # Sign-in sessions
    # ------------------------------------------------------------------
    @staticmethod
    def _session_hash(token: str) -> str:
        return hashlib.sha256(("tincan-session:" + token).encode("utf-8")).hexdigest()

    def create_session(self, account_peer_id: str, ttl_seconds: Optional[int] = None) -> str:
        """Issue a session token for an account that just proved who it is.

        Only a hash of the token is stored. The caller hands the raw token to
        the browser in an HttpOnly cookie.
        """
        account_peer_id = self.resolve_account_peer_id(account_peer_id)
        if not self.get_account_by_peer(account_peer_id):
            raise ValueError("Unknown account")
        token = secrets.token_urlsafe(32)
        now = time.time()
        ttl = int(ttl_seconds or self.SESSION_TTL_SECONDS)
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO account_sessions (session_hash, account_peer_id, created_at, expires_at, last_seen_at) "
                "VALUES (?, ?, ?, ?, ?)",
                (self._session_hash(token), account_peer_id, now, now + ttl, now),
            )
            conn.commit()
        return token

    def resolve_session(self, token: str) -> Optional[Dict]:
        """Return the signed-in account for a session token, or None."""
        if not token or not isinstance(token, str) or len(token) > 256:
            return None
        now = time.time()
        with self._connect() as conn:
            row = conn.execute(
                "SELECT account_peer_id, expires_at, revoked FROM account_sessions WHERE session_hash = ?",
                (self._session_hash(token),),
            ).fetchone()
            if not row or row[2] or row[1] < now:
                return None
            conn.execute(
                "UPDATE account_sessions SET last_seen_at = ? WHERE session_hash = ?",
                (now, self._session_hash(token)),
            )
            conn.commit()
        return self.get_account_by_peer(row[0])

    def revoke_session(self, token: str) -> bool:
        if not token:
            return False
        with self._connect() as conn:
            cur = conn.execute(
                "UPDATE account_sessions SET revoked = 1 WHERE session_hash = ?", (self._session_hash(token),)
            )
            conn.commit()
            return cur.rowcount > 0

    # ------------------------------------------------------------------
    # Brain Arena: per-account duel billing
    # ------------------------------------------------------------------
    @staticmethod
    def estimate_side_tokens(prompt: str, max_tokens: int) -> int:
        """Worst-case tokens one duel side can use: the prompt (~4 chars per
        token, rounded up) plus the completion cap."""
        prompt_tokens = (len(prompt or "") + 3) // 4 + 8  # + chat-template overhead
        return int(prompt_tokens + max(0, int(max_tokens)))

    @classmethod
    def _compute_arena_match_status(cls, sides: Dict[str, Dict]) -> str:
        active = [s for s in cls.SIDES if s in sides]
        if not active:
            return "open"
        settled_statuses = ("billed", "failed", "refunded")
        if all((sides[s].get("status") in settled_statuses) for s in active):
            succeeded = sum(1 for s in active if sides[s].get("status") == "billed")
            return "complete" if succeeded >= 2 else "failed"
        return "open"

    @classmethod
    def _parse_models_and_sides(cls, row) -> tuple:
        d = dict(row)
        raw_models = d.get("models_json")
        models: List[str] = []
        if isinstance(raw_models, str) and raw_models.strip():
            try:
                parsed = json.loads(raw_models)
                if isinstance(parsed, list):
                    models = [str(m) for m in parsed if m]
            except Exception:
                models = []
        if not models:
            models = [m for m in (d.get("model_a"), d.get("model_b")) if m]

        raw_sides = d.get("sides_json")
        sides: Dict[str, Dict] = {}
        if isinstance(raw_sides, str) and raw_sides.strip():
            try:
                parsed = json.loads(raw_sides)
                if isinstance(parsed, dict):
                    sides = parsed
            except Exception:
                sides = {}
        if not sides:
            for idx, side_key in enumerate(cls.SIDES[:len(models)]):
                col = side_key.lower()
                tok = d.get(f"tokens_{col}") if side_key in ("A", "B") else None
                cost = d.get(f"cost_{col}_usd") if side_key in ("A", "B") else None
                sides[side_key] = {
                    "model": models[idx],
                    "tokens": tok,
                    "cost_usd": round(float(cost or 0.0), 6) if tok is not None else 0.0,
                    "status": "billed" if tok is not None else "pending",
                }
        return d, models, sides

    @classmethod
    def _hydrate_arena_match(cls, row, token_balance: Optional[int] = None) -> Dict:
        d, models, sides = cls._parse_models_and_sides(row)
        ordered_sides = [s for s in cls.SIDES if s in sides]
        d["models"] = models
        d["sides"] = {s: sides[s] for s in ordered_sides}
        d["cost_breakdown"] = [
            {
                "side": s,
                "model": sides[s].get("model", ""),
                "tokens": sides[s].get("tokens"),
                "cost_usd": round(float(sides[s].get("cost_usd") or 0.0), 6),
                "status": sides[s].get("status", "pending"),
            }
            for s in ordered_sides
        ]
        if token_balance is not None:
            d["token_balance"] = int(token_balance)
        return d

    def create_arena_match(
        self,
        account_peer_id: str,
        model_a: Optional[str] = None,
        model_b: Optional[str] = None,
        prompt_preview: str = "",
        *,
        models: Optional[List[str]] = None,
        max_tokens: Optional[int] = None,
        estimated_tokens_per_side: Optional[int] = None,
        side_token_costs: Optional[Dict[str, int]] = None,
        side_usd_costs: Optional[Dict[str, float]] = None,
        precharge: bool = False,
    ) -> Dict:
        if models is not None:
            if not isinstance(models, (list, tuple)):
                raise ArenaBillingError("invalid_models", "models must be a list of 2 to 4 model IDs.", 400)
            resolved_models: List[str] = []
            for m in models:
                if not isinstance(m, str) or not m.strip():
                    raise ArenaBillingError("invalid_models", "Each model ID must be a non-empty string.", 400)
                resolved_models.append(m.strip())
            if not (2 <= len(resolved_models) <= 4):
                raise ArenaBillingError("invalid_models", "Arena matches require between 2 and 4 models.", 400)
            if len({m.lower() for m in resolved_models}) != len(resolved_models):
                raise ArenaBillingError("invalid_models", "Arena match models must be unique (duplicates not allowed).", 400)
        else:
            if not isinstance(model_a, str) or not model_a.strip() or not isinstance(model_b, str) or not model_b.strip():
                raise ArenaBillingError("invalid_models", "At least 2 non-empty models are required.", 400)
            resolved_models = [model_a.strip(), model_b.strip()]
            if resolved_models[0].lower() == resolved_models[1].lower():
                raise ArenaBillingError("invalid_models", "Arena match models must be unique (duplicates not allowed).", 400)

        account_peer_id = self.resolve_account_peer_id(account_peer_id)
        account = self.get_account_by_peer(account_peer_id)
        if not account:
            raise ArenaBillingError("sign_in_required", "Sign in to start a Brain Arena duel.", 401)

        active_sides = list(self.SIDES[:len(resolved_models)])
        if side_token_costs is not None:
            side_req = {s: max(0, int(side_token_costs.get(s, 0))) for s in active_sides}
        elif estimated_tokens_per_side is not None:
            est = max(1, int(estimated_tokens_per_side))
            side_req = {s: est for s in active_sides}
        elif max_tokens is not None or models is not None:
            mt = 512 if max_tokens is None else max(0, int(max_tokens))
            est = self.estimate_side_tokens(prompt_preview, mt)
            side_req = {s: est for s in active_sides}
        else:
            side_req = {s: 1 for s in active_sides}
        total_required = sum(side_req.values())

        match_id = "arena_" + uuid.uuid4().hex
        now = time.time()
        clean_prompt = (prompt_preview or "")[:80]
        with self._connect(isolation_level=None) as conn:
            conn.row_factory = sqlite3.Row
            conn.execute("BEGIN IMMEDIATE")
            try:
                acct = conn.execute("SELECT * FROM accounts WHERE peer_id = ?", (account_peer_id,)).fetchone()
                if not acct:
                    raise ArenaBillingError("sign_in_required", "Sign in to start a Brain Arena duel.", 401)
                balance = int(acct["token_balance"] or 0)
                open_reserved = 0
                stale_cutoff = now - 300.0
                open_rows = conn.execute(
                    "SELECT match_id, created_at, sides_json FROM arena_matches WHERE account_peer_id = ? AND status = 'open'",
                    (account_peer_id,),
                ).fetchall()
                for open_row in open_rows:
                    raw_s = open_row["sides_json"]
                    created_at = float(open_row["created_at"] or 0.0)
                    if isinstance(raw_s, str) and raw_s.strip():
                        try:
                            s_map = json.loads(raw_s)
                            if isinstance(s_map, dict):
                                has_in_flight = any(
                                    isinstance(sv, dict) and sv.get("status") == "in_flight"
                                    for sv in s_map.values()
                                )
                                if created_at < stale_cutoff and not has_in_flight:
                                    for sv in s_map.values():
                                        if isinstance(sv, dict) and sv.get("status") == "pending":
                                            sv["status"] = "failed"
                                            sv["reserved_tokens"] = 0
                                            sv["in_flight_tokens"] = 0
                                            sv["error"] = "expired"
                                    expired_status = self._compute_arena_match_status(s_map)
                                    conn.execute(
                                        "UPDATE arena_matches SET sides_json = ?, status = ? WHERE match_id = ?",
                                        (json.dumps(s_map), expired_status, open_row["match_id"]),
                                    )
                                    continue
                                for sv in s_map.values():
                                    if isinstance(sv, dict) and sv.get("status") in ("pending", "in_flight"):
                                        open_reserved += max(0, int(sv.get("reserved_tokens") or 0))
                        except Exception:
                            pass
                available = balance - open_reserved
                if balance <= 0 or available < total_required:
                    raise ArenaBillingError(
                        "insufficient_tokens",
                        f"Insufficient tokens: needs at least {total_required} across {len(active_sides)} sides, "
                        f"available is {max(0, available)} (balance {balance}, reserved {open_reserved}).",
                        402,
                        required_tokens=total_required,
                        token_balance=balance,
                        available_tokens=max(0, available),
                        side_count=len(active_sides),
                    )
                sides_map: Dict[str, Dict] = {}
                if precharge:
                    total_usd = 0.0
                    for idx, s in enumerate(active_sides):
                        m = resolved_models[idx]
                        tok = side_req[s]
                        usd = round(max(0.0, float((side_usd_costs or {}).get(s, 0.0))), 6)
                        total_usd = round(total_usd + usd, 6)
                        sides_map[s] = {
                            "model": m,
                            "tokens": tok,
                            "cost_usd": usd,
                            "status": "billed",
                            "reserved_tokens": 0,
                            "in_flight_tokens": 0,
                        }
                    new_balance = max(0, balance - total_required)
                    new_credit = max(0.0, round(float(acct["credit_balance_usd"] or 0.0) - total_usd, 6))
                    new_used = int(acct["total_tokens_used"] or 0) + total_required
                    new_billed = round(float(acct["total_billed_usd"] or 0.0) + total_usd, 6)
                    conn.execute(
                        "UPDATE accounts SET token_balance = ?, credit_balance_usd = ?, total_tokens_used = ?, "
                        "total_billed_usd = ? WHERE peer_id = ?",
                        (new_balance, new_credit, new_used, new_billed, account_peer_id),
                    )
                    for idx, s in enumerate(active_sides):
                        m = resolved_models[idx]
                        tok = sides_map[s]["tokens"]
                        usd = sides_map[s]["cost_usd"]
                        note_obj = {
                            "arena_match": match_id,
                            "side": s,
                            "model_a": resolved_models[0],
                            "model_b": resolved_models[1],
                        }
                        if len(resolved_models) > 2:
                            note_obj["models"] = resolved_models
                        conn.execute(
                            "INSERT INTO token_ledger (peer_id, prompt_tokens, completion_tokens, total_tokens, cost_usd, "
                            "model, timestamp, note, kind, match_id, arena_side) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'arena', ?, ?)",
                            (account_peer_id, 0, tok, tok, usd, m, now, json.dumps(note_obj, separators=(",", ":")), match_id, s),
                        )
                    tokens_a = sides_map["A"]["tokens"]
                    cost_a_usd = sides_map["A"]["cost_usd"]
                    tokens_b = sides_map["B"]["tokens"]
                    cost_b_usd = sides_map["B"]["cost_usd"]
                    total_tokens = total_required
                    total_cost_usd = total_usd
                    match_status = self._compute_arena_match_status(sides_map)
                else:
                    for idx, s in enumerate(active_sides):
                        sides_map[s] = {
                            "model": resolved_models[idx],
                            "tokens": None,
                            "cost_usd": 0.0,
                            "status": "pending",
                            "reserved_tokens": int(side_req[s]),
                            "in_flight_tokens": 0,
                        }
                    tokens_a = None
                    cost_a_usd = None
                    tokens_b = None
                    cost_b_usd = None
                    total_tokens = 0
                    total_cost_usd = 0.0
                    match_status = "open"
                    new_balance = balance

                conn.execute(
                    "INSERT INTO arena_matches (match_id, account_peer_id, model_a, model_b, prompt_preview, created_at, "
                    "status, tokens_a, cost_a_usd, tokens_b, cost_b_usd, total_tokens, total_cost_usd, models_json, sides_json) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (
                        match_id, account_peer_id, resolved_models[0], resolved_models[1], clean_prompt, now,
                        match_status, tokens_a, cost_a_usd, tokens_b, cost_b_usd, total_tokens, total_cost_usd,
                        json.dumps(resolved_models), json.dumps(sides_map),
                    ),
                )
                conn.execute("COMMIT")
            except Exception:
                conn.execute("ROLLBACK")
                raise

        match = self.get_arena_match(match_id)
        if match is not None:
            match["token_balance"] = new_balance
        return match

    def get_arena_match(self, match_id: str) -> Optional[Dict]:
        if not match_id:
            return None
        with self._connect() as conn:
            conn.row_factory = sqlite3.Row
            row = conn.execute("SELECT * FROM arena_matches WHERE match_id = ?", (match_id,)).fetchone()
            if not row:
                return None
            acct = conn.execute(
                "SELECT token_balance FROM accounts WHERE peer_id = ?", (row["account_peer_id"],)
            ).fetchone()
            bal = int(acct["token_balance"]) if acct else None
            return self._hydrate_arena_match(row, token_balance=bal)

    def authorize_arena_side(self, account_peer_id: str, match_id: str, side: str, model: str,
                             required_tokens: int) -> Dict:
        """Check, before any model is called, that this side of this match may
        be dispatched and that the account can cover its worst-case cost, and
        atomically mark the side in_flight so concurrent calls cannot double-spend."""
        account_peer_id = self.resolve_account_peer_id(account_peer_id)
        side = (side or "").upper()
        if side not in self.SIDES:
            raise ArenaBillingError("bad_side", f"arena_side must be one of {self.SIDES}.", 400)
        req_tok = max(0, int(required_tokens))
        with self._connect(isolation_level=None) as conn:
            conn.row_factory = sqlite3.Row
            conn.execute("BEGIN IMMEDIATE")
            committed = False
            try:
                row = conn.execute("SELECT * FROM arena_matches WHERE match_id = ?", (match_id,)).fetchone()
                if not row:
                    raise ArenaBillingError("match_not_found", "Unknown arena match.", 404)
                if row["account_peer_id"] != account_peer_id:
                    raise ArenaBillingError("match_forbidden", "This arena match belongs to another account.", 403)
                _, _models, sides = self._parse_models_and_sides(row)
                if side not in sides:
                    raise ArenaBillingError("bad_side", f"Side {side} is not active in this match.", 400)
                expected = sides[side]["model"]
                if model != expected:
                    raise ArenaBillingError("model_mismatch", f"Side {side} of this match is {expected}, not {model}.", 400)
                side_status = sides[side].get("status", "pending")
                if side_status != "pending":
                    raise ArenaBillingError(
                        "side_already_billed",
                        f"Side {side} of this match already ran or is in flight ({side_status}).",
                        409,
                    )
                acct = conn.execute("SELECT * FROM accounts WHERE peer_id = ?", (account_peer_id,)).fetchone()
                balance = int(acct["token_balance"] or 0) if acct else 0
                other_in_flight = 0
                open_rows = conn.execute(
                    "SELECT sides_json FROM arena_matches WHERE account_peer_id = ? AND status = 'open'",
                    (account_peer_id,),
                ).fetchall()
                for open_row in open_rows:
                    raw_s = open_row["sides_json"]
                    if isinstance(raw_s, str) and raw_s.strip():
                        try:
                            s_map = json.loads(raw_s)
                            if isinstance(s_map, dict):
                                for sv in s_map.values():
                                    if isinstance(sv, dict) and sv.get("status") == "in_flight":
                                        other_in_flight += max(0, int(sv.get("in_flight_tokens") or 0))
                        except Exception:
                            pass
                available = balance - other_in_flight
                if available < req_tok:
                    sides[side]["status"] = "failed"
                    sides[side]["reserved_tokens"] = 0
                    sides[side]["in_flight_tokens"] = 0
                    sides[side]["error"] = "insufficient_tokens"
                    new_status = self._compute_arena_match_status(sides)
                    conn.execute(
                        "UPDATE arena_matches SET sides_json = ?, status = ? WHERE match_id = ?",
                        (json.dumps(sides), new_status, match_id),
                    )
                    conn.execute("COMMIT")
                    committed = True
                    raise ArenaBillingError(
                        "insufficient_tokens",
                        f"Insufficient tokens for side {side}: needs up to {req_tok}, balance is {balance} "
                        f"(in-flight {other_in_flight}, available {max(0, available)}).",
                        402,
                        side=side,
                        required_tokens=req_tok,
                        token_balance=balance,
                        available_tokens=max(0, available),
                    )
                sides[side]["status"] = "in_flight"
                sides[side]["in_flight_tokens"] = req_tok
                conn.execute(
                    "UPDATE arena_matches SET sides_json = ? WHERE match_id = ?",
                    (json.dumps(sides), match_id),
                )
                conn.execute("COMMIT")
                committed = True
            except Exception:
                if not committed:
                    conn.execute("ROLLBACK")
                raise
        return self.get_arena_match(match_id)

    def bill_arena_side(self, account_peer_id: str, match_id: str, side: str, model: str,
                        prompt_tokens: int, completion_tokens: int, total_tokens: int,
                        cost_usd: float) -> Dict:
        """Charge one duel side to the signed-in account, tag the ledger row as
        an arena match, and store the side's cost on the match. One transaction."""
        account_peer_id = self.resolve_account_peer_id(account_peer_id)
        side = (side or "").upper()
        now = time.time()
        total_tokens = max(0, int(total_tokens))
        cost_usd = round(max(0.0, float(cost_usd or 0.0)), 6)
        with self._connect(isolation_level=None) as conn:
            conn.row_factory = sqlite3.Row
            conn.execute("BEGIN IMMEDIATE")
            try:
                match = conn.execute("SELECT * FROM arena_matches WHERE match_id = ?", (match_id,)).fetchone()
                if not match or match["account_peer_id"] != account_peer_id:
                    raise ArenaBillingError("match_not_found", "Unknown arena match.", 404)
                _, models, sides = self._parse_models_and_sides(match)
                if side not in sides:
                    raise ArenaBillingError("bad_side", f"Side {side} is not active in this match.", 400)
                if sides[side].get("status") not in ("pending", "in_flight"):
                    raise ArenaBillingError("side_already_billed", f"Side {side} of this match already ran.", 409)
                acct = conn.execute("SELECT * FROM accounts WHERE peer_id = ?", (account_peer_id,)).fetchone()
                if not acct:
                    raise ArenaBillingError("sign_in_required", "Account not found.", 401)
                new_balance = max(0, int(acct["token_balance"]) - total_tokens)
                new_credit = max(0.0, round(float(acct["credit_balance_usd"]) - cost_usd, 6))
                new_used = int(acct["total_tokens_used"]) + total_tokens
                new_billed = round(float(acct["total_billed_usd"]) + cost_usd, 6)
                conn.execute(
                    "UPDATE accounts SET token_balance = ?, credit_balance_usd = ?, total_tokens_used = ?, "
                    "total_billed_usd = ? WHERE peer_id = ?",
                    (new_balance, new_credit, new_used, new_billed, account_peer_id),
                )
                note_obj = {
                    "arena_match": match_id,
                    "side": side,
                    "model_a": match["model_a"],
                    "model_b": match["model_b"],
                }
                if len(models) > 2:
                    note_obj["models"] = models
                note = json.dumps(note_obj, separators=(",", ":"))
                conn.execute(
                    "INSERT INTO token_ledger (peer_id, prompt_tokens, completion_tokens, total_tokens, cost_usd, "
                    "model, timestamp, note, kind, match_id, arena_side) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'arena', ?, ?)",
                    (account_peer_id, int(prompt_tokens), int(completion_tokens), total_tokens, cost_usd,
                     model, now, note, match_id, side),
                )
                sides[side] = {
                    "model": sides[side].get("model") or model,
                    "tokens": total_tokens,
                    "cost_usd": cost_usd,
                    "status": "billed",
                    "reserved_tokens": 0,
                    "in_flight_tokens": 0,
                }
                match_total_tokens = sum(int(s.get("tokens") or 0) for s in sides.values() if s.get("status") == "billed")
                match_total_cost = round(sum(float(s.get("cost_usd") or 0.0) for s in sides.values() if s.get("status") == "billed"), 6)
                new_status = self._compute_arena_match_status(sides)
                if side == "A":
                    conn.execute(
                        "UPDATE arena_matches SET tokens_a = ?, cost_a_usd = ?, sides_json = ?, "
                        "total_tokens = ?, total_cost_usd = ?, status = ? WHERE match_id = ?",
                        (total_tokens, cost_usd, json.dumps(sides), match_total_tokens, match_total_cost, new_status, match_id),
                    )
                elif side == "B":
                    conn.execute(
                        "UPDATE arena_matches SET tokens_b = ?, cost_b_usd = ?, sides_json = ?, "
                        "total_tokens = ?, total_cost_usd = ?, status = ? WHERE match_id = ?",
                        (total_tokens, cost_usd, json.dumps(sides), match_total_tokens, match_total_cost, new_status, match_id),
                    )
                else:
                    conn.execute(
                        "UPDATE arena_matches SET sides_json = ?, total_tokens = ?, total_cost_usd = ?, status = ? "
                        "WHERE match_id = ?",
                        (json.dumps(sides), match_total_tokens, match_total_cost, new_status, match_id),
                    )
                conn.execute("COMMIT")
            except Exception:
                conn.execute("ROLLBACK")
                raise
        updated = self.get_arena_match(match_id)
        return {
            "peer_id": account_peer_id,
            "kind": "arena",
            "match_id": match_id,
            "side": side,
            "model": model,
            "prompt_tokens": int(prompt_tokens),
            "completion_tokens": int(completion_tokens),
            "tokens_billed": total_tokens,
            "cost_usd": cost_usd,
            "remaining_token_balance": new_balance,
            "remaining_credit_usd": new_credit,
            "total_tokens_consumed": new_used,
            "total_billed_usd": new_billed,
            "match_total_tokens": updated["total_tokens"],
            "match_total_cost_usd": updated["total_cost_usd"],
            "cost_breakdown": updated["cost_breakdown"],
        }

    def refund_arena_side(self, account_peer_id: str, match_id: str, side: str, reason: str = "") -> Dict:
        """Atomically and idempotently fail/refund a single Arena side without touching other sides.

        - 'pending' -> 'failed' (0 tokens, $0.00 charged)
        - 'billed' -> 'refunded' (credits exact side tokens & USD back + writes kind='arena_refund' ledger row)
        - already 'failed'/'refunded' -> idempotent no-op
        """
        account_peer_id = self.resolve_account_peer_id(account_peer_id)
        side = (side or "").upper()
        now = time.time()
        clean_reason = str(reason or "")[:200]
        refunded_tokens = 0
        refunded_cost_usd = 0.0
        already_settled = False
        new_balance = 0

        with self._connect(isolation_level=None) as conn:
            conn.row_factory = sqlite3.Row
            conn.execute("BEGIN IMMEDIATE")
            try:
                match = conn.execute("SELECT * FROM arena_matches WHERE match_id = ?", (match_id,)).fetchone()
                if not match:
                    raise ArenaBillingError("match_not_found", "Unknown arena match.", 404)
                if match["account_peer_id"] != account_peer_id:
                    raise ArenaBillingError("match_forbidden", "This arena match belongs to another account.", 403)
                _, _models, sides = self._parse_models_and_sides(match)
                if side not in sides:
                    raise ArenaBillingError("bad_side", f"Side {side} is not active in this match.", 400)
                acct = conn.execute("SELECT * FROM accounts WHERE peer_id = ?", (account_peer_id,)).fetchone()
                if not acct:
                    raise ArenaBillingError("sign_in_required", "Account not found.", 401)

                side_info = sides[side]
                cur_status = side_info.get("status", "pending")
                if cur_status in ("failed", "refunded"):
                    already_settled = True
                    new_balance = int(acct["token_balance"] or 0)
                elif cur_status in ("pending", "in_flight"):
                    sides[side] = {
                        "model": side_info.get("model", ""),
                        "tokens": 0,
                        "cost_usd": 0.0,
                        "status": "failed",
                        "reserved_tokens": 0,
                        "in_flight_tokens": 0,
                        "reason": clean_reason,
                    }
                    new_balance = int(acct["token_balance"] or 0)
                elif cur_status == "billed":
                    refunded_tokens = max(0, int(side_info.get("tokens") or 0))
                    refunded_cost_usd = round(max(0.0, float(side_info.get("cost_usd") or 0.0)), 6)
                    new_balance = int(acct["token_balance"] or 0) + refunded_tokens
                    new_credit = round(float(acct["credit_balance_usd"] or 0.0) + refunded_cost_usd, 6)
                    new_used = max(0, int(acct["total_tokens_used"] or 0) - refunded_tokens)
                    new_billed = max(0.0, round(float(acct["total_billed_usd"] or 0.0) - refunded_cost_usd, 6))
                    conn.execute(
                        "UPDATE accounts SET token_balance = ?, credit_balance_usd = ?, total_tokens_used = ?, "
                        "total_billed_usd = ? WHERE peer_id = ?",
                        (new_balance, new_credit, new_used, new_billed, account_peer_id),
                    )
                    note = json.dumps({
                        "arena_match": match_id,
                        "side": side,
                        "reason": clean_reason,
                        "refund_tokens": refunded_tokens,
                        "refund_cost_usd": refunded_cost_usd,
                    }, separators=(",", ":"))
                    conn.execute(
                        "INSERT INTO token_ledger (peer_id, prompt_tokens, completion_tokens, total_tokens, cost_usd, "
                        "model, timestamp, note, kind, match_id, arena_side) VALUES (?, 0, 0, ?, ?, ?, ?, ?, 'arena_refund', ?, ?)",
                        (account_peer_id, -refunded_tokens, -refunded_cost_usd, side_info.get("model", ""),
                         now, note, match_id, side),
                    )
                    sides[side] = {
                        "model": side_info.get("model", ""),
                        "tokens": 0,
                        "cost_usd": 0.0,
                        "status": "refunded",
                        "reserved_tokens": 0,
                        "in_flight_tokens": 0,
                        "refunded_tokens": refunded_tokens,
                        "refunded_cost_usd": refunded_cost_usd,
                        "reason": clean_reason,
                    }

                if not already_settled:
                    match_total_tokens = sum(
                        int(s.get("tokens") or 0) for s in sides.values() if s.get("status") == "billed"
                    )
                    match_total_cost = round(
                        sum(float(s.get("cost_usd") or 0.0) for s in sides.values() if s.get("status") == "billed"), 6
                    )
                    new_status = self._compute_arena_match_status(sides)
                    if side == "A":
                        conn.execute(
                            "UPDATE arena_matches SET tokens_a = 0, cost_a_usd = 0.0, sides_json = ?, "
                            "total_tokens = ?, total_cost_usd = ?, status = ? WHERE match_id = ?",
                            (json.dumps(sides), match_total_tokens, match_total_cost, new_status, match_id),
                        )
                    elif side == "B":
                        conn.execute(
                            "UPDATE arena_matches SET tokens_b = 0, cost_b_usd = 0.0, sides_json = ?, "
                            "total_tokens = ?, total_cost_usd = ?, status = ? WHERE match_id = ?",
                            (json.dumps(sides), match_total_tokens, match_total_cost, new_status, match_id),
                        )
                    else:
                        conn.execute(
                            "UPDATE arena_matches SET sides_json = ?, total_tokens = ?, total_cost_usd = ?, status = ? "
                            "WHERE match_id = ?",
                            (json.dumps(sides), match_total_tokens, match_total_cost, new_status, match_id),
                        )
                conn.execute("COMMIT")
            except Exception:
                conn.execute("ROLLBACK")
                raise

        updated = self.get_arena_match(match_id)
        return {
            "match_id": match_id,
            "side": side,
            "refunded": True,
            "already_settled": already_settled,
            "refunded_tokens": refunded_tokens,
            "refunded_cost_usd": refunded_cost_usd,
            "token_balance": new_balance,
            "match": updated,
        }

    def record_arena_vote(self, account_peer_id: str, match_id: str, winner_side: str, feedback: str = "") -> Dict:
        account_peer_id = self.resolve_account_peer_id(account_peer_id)
        winner_side = (winner_side or "").upper()
        if winner_side not in self.SIDES:
            raise ArenaBillingError("bad_side", "winner_side must be one of A, B, C, or D.", 400)
        clean_feedback = str(feedback or "").strip()[:500]
        with self._connect(isolation_level=None) as conn:
            conn.row_factory = sqlite3.Row
            conn.execute("BEGIN IMMEDIATE")
            try:
                row = conn.execute("SELECT * FROM arena_matches WHERE match_id = ?", (match_id,)).fetchone()
                if not row:
                    raise ArenaBillingError("match_not_found", "Unknown arena match.", 404)
                if row["account_peer_id"] != account_peer_id:
                    raise ArenaBillingError("match_forbidden", "This arena match belongs to another account.", 403)
                _, _models, sides = self._parse_models_and_sides(row)
                if winner_side not in sides:
                    raise ArenaBillingError("bad_side", f"Side {winner_side} is not active in this match.", 400)
                if row["status"] != "complete":
                    raise ArenaBillingError("match_incomplete", "All active sides must settle before voting.", 409)
                if sides[winner_side].get("status") in ("failed", "refunded"):
                    raise ArenaBillingError("side_failed", f"Cannot vote for failed or refunded side {winner_side}.", 400)
                if row["winner_side"]:
                    raise ArenaBillingError("already_voted", "This match already has a vote.", 409)
                winner_alias = sides[winner_side]["model"]
                cur = conn.execute(
                    "UPDATE arena_matches SET winner_side = ?, winner_alias = ?, voted_at = ?, vote_feedback = ? "
                    "WHERE match_id = ? AND (winner_side IS NULL OR winner_side = '')",
                    (winner_side, winner_alias, time.time(), clean_feedback, match_id),
                )
                if cur.rowcount == 0:
                    raise ArenaBillingError("already_voted", "This match already has a vote.", 409)
                conn.execute("COMMIT")
            except Exception:
                conn.execute("ROLLBACK")
                raise
        return self.get_arena_match(match_id)

    def get_billing_summary(self, peer_id: str, limit: int = 10) -> Dict:
        """Retrieve token billing balance and recent ledger invoices for a peer."""
        peer_id = self.resolve_account_peer_id(peer_id)
        account = self.get_account_by_peer(peer_id)
        if not account:
            return {"error": "Account not found", "peer_id": peer_id}

        with self._connect() as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT prompt_tokens, completion_tokens, total_tokens, cost_usd, model, timestamp,
                       kind, match_id, arena_side
                FROM token_ledger
                WHERE peer_id = ?
                ORDER BY timestamp DESC
                LIMIT ?
                """,
                (peer_id, limit),
            )
            ledger_entries = [dict(row) for row in cursor.fetchall()]

        return {
            "peer_id": peer_id,
            "full_name": account["full_name"],
            "email": account["email"],
            "token_balance": account["token_balance"],
            "credit_balance_usd": account["credit_balance_usd"],
            "total_tokens_used": account["total_tokens_used"],
            "total_billed_usd": account["total_billed_usd"],
            "recent_invoices": ledger_entries,
        }


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Peer Account & Token Billing Tool")
    subparsers = parser.add_subparsers(dest="command")

    reg_p = subparsers.add_parser("register", help="Register a connected peer account")
    reg_p.add_argument("--peer-id", required=True)
    reg_p.add_argument("--name", required=True)
    reg_p.add_argument("--phone", required=True)
    reg_p.add_argument("--email", required=True)

    bill_p = subparsers.add_parser("bill", help="Bill tokens for a peer")
    bill_p.add_argument("--peer-id", required=True)
    bill_p.add_argument("--tokens", type=int, default=1000)
    bill_p.add_argument("--cost", type=float, default=0.002)
    bill_p.add_argument("--model", default="gemini-brain")

    topup_p = subparsers.add_parser("topup", help="Top up account tokens/credits")
    topup_p.add_argument("--peer-id", required=True)
    topup_p.add_argument("--tokens", type=int, default=100000)
    topup_p.add_argument("--amount", type=float, default=5.00)

    summary_p = subparsers.add_parser("summary", help="Get billing summary for a peer")
    summary_p.add_argument("--peer-id", required=True)

    args = parser.parse_args()
    registry = PeerAccountRegistry()

    if args.command == "register":
        acc = registry.register_account(args.peer_id, args.name, args.phone, args.email)
        print(f"Registered {acc['peer_id']}: Balance = {acc['token_balance']} tokens (${acc['credit_balance_usd']})")
    elif args.command == "bill":
        rec = registry.bill_tokens(
            peer_id=args.peer_id,
            prompt_tokens=args.tokens // 2,
            completion_tokens=args.tokens // 2,
            total_tokens=args.tokens,
            cost_usd=args.cost,
            model=args.model,
        )
        print(f"Billed {args.tokens} tokens to {args.peer_id}. Remaining balance: {rec['remaining_token_balance']}")
    elif args.command == "topup":
        acc = registry.top_up_credits(args.peer_id, amount_usd=args.amount, tokens=args.tokens)
        print(f"Top-up successful! New balance: {acc['token_balance']} tokens (${acc['credit_balance_usd']})")
    elif args.command == "summary":
        summary = registry.get_billing_summary(args.peer_id)
        print(f"Billing Summary: {summary}")
    else:
        parser.print_help()
