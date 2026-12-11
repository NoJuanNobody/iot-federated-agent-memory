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
            if "vote_feedback" not in match_cols:
                cursor.execute("ALTER TABLE arena_matches ADD COLUMN vote_feedback TEXT NOT NULL DEFAULT ''")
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

    def create_arena_match(self, account_peer_id: str, model_a: str, model_b: str, prompt_preview: str = "") -> Dict:
        account_peer_id = self.resolve_account_peer_id(account_peer_id)
        account = self.get_account_by_peer(account_peer_id)
        if not account:
            raise ArenaBillingError("sign_in_required", "Sign in to start a Brain Arena duel.", 401)
        if int(account.get("token_balance") or 0) <= 0:
            raise ArenaBillingError(
                "insufficient_tokens", "Insufficient tokens: balance is 0. Top up to duel.", 402,
                token_balance=0,
            )
        match_id = "arena_" + uuid.uuid4().hex
        now = time.time()
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO arena_matches (match_id, account_peer_id, model_a, model_b, prompt_preview, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (match_id, account_peer_id, model_a, model_b, (prompt_preview or "")[:80], now),
            )
            conn.commit()
        return self.get_arena_match(match_id)

    def get_arena_match(self, match_id: str) -> Optional[Dict]:
        if not match_id:
            return None
        with self._connect() as conn:
            conn.row_factory = sqlite3.Row
            row = conn.execute("SELECT * FROM arena_matches WHERE match_id = ?", (match_id,)).fetchone()
            return dict(row) if row else None

    def authorize_arena_side(self, account_peer_id: str, match_id: str, side: str, model: str,
                             required_tokens: int) -> Dict:
        """Check, before any model is called, that this side of this match may
        be dispatched and that the account can cover its worst-case cost."""
        account_peer_id = self.resolve_account_peer_id(account_peer_id)
        side = (side or "").upper()
        if side not in ("A", "B"):
            raise ArenaBillingError("bad_side", "arena_side must be 'A' or 'B'.", 400)
        match = self.get_arena_match(match_id)
        if not match:
            raise ArenaBillingError("match_not_found", "Unknown arena match.", 404)
        if match["account_peer_id"] != account_peer_id:
            raise ArenaBillingError("match_forbidden", "This arena match belongs to another account.", 403)
        expected = match["model_a"] if side == "A" else match["model_b"]
        if model != expected:
            raise ArenaBillingError("model_mismatch", f"Side {side} of this match is {expected}, not {model}.", 400)
        if match[f"tokens_{side.lower()}"] is not None:
            raise ArenaBillingError("side_already_billed", f"Side {side} of this match already ran.", 409)
        account = self.get_account_by_peer(account_peer_id) or {}
        balance = int(account.get("token_balance") or 0)
        if balance < int(required_tokens):
            raise ArenaBillingError(
                "insufficient_tokens",
                f"Insufficient tokens for side {side}: needs up to {int(required_tokens)}, balance is {balance}.",
                402, side=side, required_tokens=int(required_tokens), token_balance=balance,
            )
        return match

    def bill_arena_side(self, account_peer_id: str, match_id: str, side: str, model: str,
                        prompt_tokens: int, completion_tokens: int, total_tokens: int,
                        cost_usd: float) -> Dict:
        """Charge one duel side to the signed-in account, tag the ledger row as
        an arena match, and store the side's cost on the match. One transaction."""
        account_peer_id = self.resolve_account_peer_id(account_peer_id)
        side = side.upper()
        col = side.lower()
        now = time.time()
        total_tokens = max(0, int(total_tokens))
        cost_usd = max(0.0, float(cost_usd or 0.0))
        with self._connect(isolation_level=None) as conn:
            conn.row_factory = sqlite3.Row
            conn.execute("BEGIN IMMEDIATE")
            try:
                match = conn.execute("SELECT * FROM arena_matches WHERE match_id = ?", (match_id,)).fetchone()
                if not match or match["account_peer_id"] != account_peer_id:
                    raise ArenaBillingError("match_not_found", "Unknown arena match.", 404)
                if match[f"tokens_{col}"] is not None:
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
                note = json.dumps({
                    "arena_match": match_id, "side": side,
                    "model_a": match["model_a"], "model_b": match["model_b"],
                }, separators=(",", ":"))
                conn.execute(
                    "INSERT INTO token_ledger (peer_id, prompt_tokens, completion_tokens, total_tokens, cost_usd, "
                    "model, timestamp, note, kind, match_id, arena_side) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'arena', ?, ?)",
                    (account_peer_id, int(prompt_tokens), int(completion_tokens), total_tokens, cost_usd,
                     model, now, note, match_id, side),
                )
                other = "b" if col == "a" else "a"
                done = match[f"tokens_{other}"] is not None
                conn.execute(
                    f"UPDATE arena_matches SET tokens_{col} = ?, cost_{col}_usd = ?, "
                    "total_tokens = total_tokens + ?, total_cost_usd = round(total_cost_usd + ?, 6), status = ? "
                    "WHERE match_id = ?",
                    (total_tokens, cost_usd, total_tokens, cost_usd, "complete" if done else "open", match_id),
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
        }

    def record_arena_vote(self, account_peer_id: str, match_id: str, winner_side: str, feedback: str = "") -> Dict:
        account_peer_id = self.resolve_account_peer_id(account_peer_id)
        winner_side = (winner_side or "").upper()
        if winner_side not in ("A", "B"):
            raise ArenaBillingError("bad_side", "winner_side must be 'A' or 'B'.", 400)
        match = self.get_arena_match(match_id)
        if not match:
            raise ArenaBillingError("match_not_found", "Unknown arena match.", 404)
        if match["account_peer_id"] != account_peer_id:
            raise ArenaBillingError("match_forbidden", "This arena match belongs to another account.", 403)
        if match["status"] != "complete":
            raise ArenaBillingError("match_incomplete", "Both sides must finish before voting.", 409)
        if match["winner_side"]:
            raise ArenaBillingError("already_voted", "This match already has a vote.", 409)
        winner_alias = match["model_a"] if winner_side == "A" else match["model_b"]
        clean_feedback = str(feedback or "").strip()[:500]
        with self._connect() as conn:
            conn.execute(
                "UPDATE arena_matches SET winner_side = ?, winner_alias = ?, voted_at = ?, vote_feedback = ? WHERE match_id = ?",
                (winner_side, winner_alias, time.time(), clean_feedback, match_id),
            )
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
