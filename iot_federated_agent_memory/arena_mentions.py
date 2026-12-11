"""Shared `@`-mention parser and Arena model resolver (Python + JS).

Provides ``MAX_ARENA_MODELS``, ``MENTION_RE``, ``short_model_name``,
``merge_arena_models``, ``parse_mentions``, ``resolve_mention``,
``resolve_prompt_mentions``, and ``render_arena_mentions_js()`` so Python
backend routes/tests and the browser Workstation/Talk/Board UI stay in lockstep.
"""

from __future__ import annotations

import re
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

MAX_ARENA_MODELS = 4
MENTION_RE = re.compile(r"(?:^|(?<=[\s(\[{\"'`,;]))@([\w.\-/:]+)")
NON_CHAT_PREFIXES: Tuple[str, ...] = ("ronin/", "rodin/", "hyper3d/", "worldlabs/")

_FENCED_CODE_RE = re.compile(r"```[\s\S]*?```")
_INLINE_CODE_RE = re.compile(r"`[^`\n]+`")
_TRAILING_PUNCT_RE = re.compile(r"[.:,;!?]+$")
_MULTI_HSPACE_RE = re.compile(r"[ \t]{2,}")
_SPACE_BEFORE_PUNCT_RE = re.compile(r"[ \t]+([.,;:!?])")


def short_model_name(model_or_id: Any) -> str:
    """Return the compact display/mention handle (last path segment) for a model dict or ID."""
    if isinstance(model_or_id, dict):
        raw = model_or_id.get("id") or model_or_id.get("model") or model_or_id.get("upstream_id") or ""
    else:
        raw = model_or_id or ""
    cleaned = str(raw).strip().lstrip("@").rstrip("/")
    if not cleaned:
        return ""
    if "/" in cleaned:
        return cleaned.split("/")[-1]
    return cleaned


def _collect_aliases(model: Dict[str, Any]) -> List[str]:
    out: List[str] = []
    seen: set[str] = set()

    def _add(val: Any) -> None:
        if val is None:
            return
        if isinstance(val, (list, tuple, set)):
            for item in val:
                _add(item)
            return
        s = str(val).strip()
        if s and s.lower() not in seen:
            seen.add(s.lower())
            out.append(s)

    _add(model.get("alias"))
    _add(model.get("aliases"))
    _add(model.get("secondary"))
    return out


def _is_non_chat_model(mid: str, mmodel: str, mup: str) -> bool:
    for candidate in (mid, mmodel, mup):
        if candidate and candidate.lower().startswith(NON_CHAT_PREFIXES):
            return True
    return False


def merge_arena_models(*model_lists: Iterable[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Merge model lists (openrouter, heretic, tee, configured), preserving first-seen order.

    Deduplicates by canonical ``(id, model)`` (and ``upstream_id`` / ``secondary`` when
    identifying the same underlying model) so configured aliases like ``gemini-brain``
    (``model='google/gemini-2.5-flash'``) merge aliases onto the first entry instead of
    colliding as ambiguous. Excludes non-chat 3D/spatial prefixes
    (``ronin/``, ``rodin/``, ``hyper3d/``, ``worldlabs/``).
    """
    merged: List[Dict[str, Any]] = []
    by_key: Dict[str, Dict[str, Any]] = {}

    for lst in model_lists:
        if not lst:
            continue
        for raw_m in lst:
            if not isinstance(raw_m, dict):
                continue
            mid = str(raw_m.get("id") or raw_m.get("model") or "").strip()
            mmodel = str(raw_m.get("model") or "").strip()
            mup = str(raw_m.get("upstream_id") or "").strip()
            msec = str(raw_m.get("secondary") or "").strip()
            if not mid or _is_non_chat_model(mid, mmodel, mup):
                continue

            canonical_keys: List[str] = []
            for k in (mid, mmodel, mup, msec):
                kl = k.lower()
                if kl and kl not in canonical_keys:
                    canonical_keys.append(kl)

            existing: Optional[Dict[str, Any]] = None
            for kl in canonical_keys:
                if kl in by_key:
                    existing = by_key[kl]
                    break

            incoming_aliases = _collect_aliases(raw_m)
            for extra in (mid, mmodel, mup):
                if extra and extra.lower() not in {a.lower() for a in incoming_aliases}:
                    incoming_aliases.append(extra)

            if existing is None:
                entry = dict(raw_m)
                entry["id"] = mid
                entry_id_low = mid.lower()
                aliases: List[str] = []
                seen_aliases: set[str] = {entry_id_low}
                for a in incoming_aliases:
                    al = a.lower()
                    if al not in seen_aliases:
                        seen_aliases.add(al)
                        aliases.append(a)
                entry["aliases"] = aliases
                merged.append(entry)
                for kl in canonical_keys:
                    by_key[kl] = entry
            else:
                entry_id_low = str(existing.get("id") or "").lower()
                existing_aliases = list(existing.get("aliases") or [])
                seen_aliases = {entry_id_low} | {str(a).lower() for a in existing_aliases}
                for a in incoming_aliases:
                    al = a.lower()
                    if al not in seen_aliases:
                        seen_aliases.add(al)
                        existing_aliases.append(a)
                existing["aliases"] = existing_aliases
                if not existing.get("model") and mmodel:
                    existing["model"] = mmodel
                if not existing.get("upstream_id") and mup:
                    existing["upstream_id"] = mup
                if not existing.get("secondary") and msec:
                    existing["secondary"] = msec
                for meta_key in ("name", "provider", "gateway", "category", "description", "pricing", "context_length"):
                    if not existing.get(meta_key) and raw_m.get(meta_key) is not None:
                        existing[meta_key] = raw_m[meta_key]
                for kl in canonical_keys:
                    by_key[kl] = existing

    return merged


def _mask_code_spans(text: str) -> Tuple[str, List[Tuple[int, int]]]:
    """Return (masked_shadow, sorted_disjoint_code_ranges)."""
    buf = list(text)
    ranges: List[Tuple[int, int]] = []

    for m in _FENCED_CODE_RE.finditer(text):
        start, end = m.span()
        ranges.append((start, end))
        for idx in range(start, end):
            buf[idx] = " "

    shadow_after_fenced = "".join(buf)
    for m in _INLINE_CODE_RE.finditer(shadow_after_fenced):
        start, end = m.span()
        ranges.append((start, end))
        for idx in range(start, end):
            buf[idx] = " "

    ranges.sort(key=lambda r: r[0])
    return "".join(buf), ranges


def _clean_prose_chunk(chunk: str) -> str:
    cleaned = _MULTI_HSPACE_RE.sub(" ", chunk)
    cleaned = _SPACE_BEFORE_PUNCT_RE.sub(r"\1", cleaned)
    return cleaned


def _reconstruct_prompt(
    text: str,
    code_ranges: Sequence[Tuple[int, int]],
    remove_ranges: Sequence[Tuple[int, int]],
) -> str:
    """Remove ``remove_ranges`` from ``text``, preserving ``code_ranges`` verbatim."""
    if not remove_ranges:
        return text.strip()

    sorted_removes = sorted(remove_ranges, key=lambda r: r[0])
    sorted_codes = sorted(code_ranges, key=lambda r: r[0])

    # Emit (is_code, slice_text) segments and coalesce adjacent non-code segments
    # so whitespace left around removed spans is normalized together.
    segments: List[Tuple[bool, str]] = []
    pos = 0
    ci = 0
    ri = 0
    n = len(text)
    nc = len(sorted_codes)
    nr = len(sorted_removes)

    def _push_prose(s: str) -> None:
        if not s:
            return
        if segments and not segments[-1][0]:
            segments[-1] = (False, segments[-1][1] + s)
        else:
            segments.append((False, s))

    while pos < n:
        next_code = sorted_codes[ci] if ci < nc else None
        next_rem = sorted_removes[ri] if ri < nr else None
        if next_code is None and next_rem is None:
            _push_prose(text[pos:])
            break
        if next_code is not None and (next_rem is None or next_code[0] <= next_rem[0]):
            if pos < next_code[0]:
                _push_prose(text[pos:next_code[0]])
            segments.append((True, text[next_code[0] : next_code[1]]))
            pos = next_code[1]
            ci += 1
        else:
            assert next_rem is not None
            if pos < next_rem[0]:
                _push_prose(text[pos:next_rem[0]])
            pos = max(pos, next_rem[1])
            ri += 1
            at_line_start = (not segments) or (not segments[-1][0] and segments[-1][1].endswith("\n")) or (segments[-1][0] and segments[-1][1].endswith("\n"))
            if at_line_start:
                while pos < n and text[pos] in (" ", "\t"):
                    if ri < nr and pos >= sorted_removes[ri][0]:
                        break
                    pos += 1

    out_parts: List[str] = []
    for is_code, seg in segments:
        out_parts.append(seg if is_code else _clean_prose_chunk(seg))
    return "".join(out_parts).strip()


def _parse_mentions_internal(text: str) -> Tuple[List[str], List[Dict[str, Any]], str, List[Tuple[int, int]]]:
    src = "" if text is None else str(text)
    if not src:
        return [], [], "", []

    masked, code_ranges = _mask_code_spans(src)
    tokens: List[Dict[str, Any]] = []
    mentions: List[str] = []
    seen_low: set[str] = set()
    remove_ranges: List[Tuple[int, int]] = []

    for m in MENTION_RE.finditer(masked):
        raw_full = m.group(1)
        start = m.start(1) - 1  # include leading '@'
        end = m.end(1)
        stripped = _TRAILING_PUNCT_RE.sub("", raw_full)
        strip_len = len(raw_full) - len(stripped)
        end -= strip_len
        if not stripped:
            continue
        tokens.append({"raw": stripped, "start": start, "end": end})
        remove_ranges.append((start, end))
        low = stripped.lower()
        if low not in seen_low:
            seen_low.add(low)
            mentions.append(stripped)

    prompt = _reconstruct_prompt(src, code_ranges, remove_ranges)
    return mentions, tokens, prompt, code_ranges


def parse_mentions(text: str) -> Dict[str, Any]:
    """Extract ``@mentions`` ignoring email addresses and fenced/inline code spans.

    Returns:
      ``{"mentions": [...], "tokens": [{"raw", "start", "end"}], "prompt": "..."}``
    """
    mentions, tokens, prompt, _ = _parse_mentions_internal(text)
    return {
        "mentions": mentions,
        "tokens": tokens,
        "prompt": prompt,
    }


def _model_fields(m: Dict[str, Any]) -> Tuple[str, str, str, List[str], List[str]]:
    mid = str(m.get("id") or "").strip().lower()
    mmodel = str(m.get("model") or "").strip().lower()
    mup = str(m.get("upstream_id") or "").strip().lower()
    aliases = [a.lower() for a in _collect_aliases(m)]
    last_segs: List[str] = []
    seen_segs: set[str] = set()
    for ident in [mid, mmodel, mup, *aliases]:
        if not ident:
            continue
        seg = ident.split("/")[-1]
        if seg and seg not in seen_segs:
            seen_segs.add(seg)
            last_segs.append(seg)
    return mid, mmodel, mup, aliases, last_segs


def resolve_mention(raw: str, models: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    """Resolve a single mention handle against merged models using 4-tier precedence."""
    raw_clean = str(raw or "").strip().lstrip("@")
    q = raw_clean.lower()
    if not q or not models:
        return {
            "raw": raw_clean,
            "status": "unknown",
            "model": None,
            "model_id": None,
            "candidates": [],
        }

    tier1: List[Dict[str, Any]] = []
    tier2: List[Dict[str, Any]] = []
    tier3: List[Dict[str, Any]] = []
    tier4: List[Dict[str, Any]] = []

    for m in models:
        if not isinstance(m, dict):
            continue
        mid, mmodel, mup, aliases, last_segs = _model_fields(m)
        if not mid and not mmodel and not mup:
            continue

        # Tier 1: Exact ID / model / upstream_id
        if q == mid or (mmodel and q == mmodel) or (mup and q == mup):
            tier1.append(m)
            continue

        # Tier 2: Exact alias (alias, aliases, secondary)
        if q in aliases:
            tier2.append(m)
            continue

        # Tier 3: Unique last-segment prefix
        if any(seg.startswith(q) for seg in last_segs):
            tier3.append(m)
            continue

        # Tier 4: Unique last-segment substring (or full-id substring if '/' in q)
        if "/" in q:
            if q in mid or (mmodel and q in mmodel) or (mup and q in mup) or any(q in a for a in aliases):
                tier4.append(m)
        else:
            if any(q in seg for seg in last_segs):
                tier4.append(m)

    for matches in (tier1, tier2, tier3, tier4):
        if len(matches) == 1:
            chosen = matches[0]
            return {
                "raw": raw_clean,
                "status": "resolved",
                "model": chosen,
                "model_id": chosen.get("id"),
                "candidates": [chosen],
            }
        if len(matches) > 1:
            return {
                "raw": raw_clean,
                "status": "ambiguous",
                "model": None,
                "model_id": None,
                "candidates": matches,
            }

    return {
        "raw": raw_clean,
        "status": "unknown",
        "model": None,
        "model_id": None,
        "candidates": [],
    }


def resolve_prompt_mentions(
    text: str,
    models: Sequence[Dict[str, Any]],
    *,
    max_models: int = MAX_ARENA_MODELS,
    known_peer_handles: Optional[Iterable[str]] = None,
    bindings: Optional[Dict[str, str]] = None,
) -> Dict[str, Any]:
    """Parse and resolve all ``@mentions`` in ``text`` against ``models``."""
    src = "" if text is None else str(text)
    limit = MAX_ARENA_MODELS if max_models is None else max(0, int(max_models))
    mentions, tokens, _, code_ranges = _parse_mentions_internal(src)

    peer_set = {
        str(h).strip().lstrip("@").lower()
        for h in (known_peer_handles or ())
        if str(h).strip()
    }
    bind_map = {
        str(k).strip().lstrip("@").lower(): str(v).strip()
        for k, v in (bindings or {}).items()
        if str(k).strip() and str(v).strip()
    }

    # Index models for fast bound-chip lookup by id / model / upstream_id
    model_by_id: Dict[str, Dict[str, Any]] = {}
    for m in models or ():
        if not isinstance(m, dict):
            continue
        for k in (m.get("id"), m.get("model"), m.get("upstream_id")):
            ks = str(k or "").strip().lower()
            if ks and ks not in model_by_id:
                model_by_id[ks] = m

    # Group token occurrences by lowercase raw handle, preserving first-seen order
    tokens_by_low: Dict[str, List[Dict[str, Any]]] = {}
    ordered_lows: List[str] = []
    for tok in tokens:
        low = tok["raw"].lower()
        if low not in tokens_by_low:
            tokens_by_low[low] = []
            ordered_lows.append(low)
        tokens_by_low[low].append(tok)

    resolved: List[Dict[str, Any]] = []
    overflow: List[Dict[str, Any]] = []
    seen_model_ids: set[str] = set()
    ambiguous: List[Dict[str, Any]] = []
    unknown: List[Dict[str, Any]] = []
    peer_mentions: List[str] = []
    remove_ranges: List[Tuple[int, int]] = []

    for low in ordered_lows:
        toks = tokens_by_low[low]
        first_tok = toks[0]
        raw_handle = first_tok["raw"]

        res: Optional[Dict[str, Any]] = None
        if low in bind_map:
            bound_target = bind_map[low]
            bound_model = model_by_id.get(bound_target.lower())
            if bound_model is not None:
                res = {
                    "raw": raw_handle,
                    "status": "resolved",
                    "model": bound_model,
                    "model_id": bound_model.get("id"),
                    "candidates": [bound_model],
                }

        if res is None:
            res = resolve_mention(raw_handle, models)

        status = res["status"]
        if status == "resolved" and res["model"] is not None:
            m = res["model"]
            mid_low = str(m.get("id") or res.get("model_id") or "").lower()
            if mid_low and mid_low not in seen_model_ids:
                seen_model_ids.add(mid_low)
                if len(resolved) < limit:
                    resolved.append(m)
                else:
                    overflow.append(m)
            for tok in toks:
                remove_ranges.append((tok["start"], tok["end"]))
        elif status == "ambiguous":
            ambiguous.append({
                "raw": raw_handle,
                "candidates": res["candidates"],
                "start": first_tok["start"],
                "end": first_tok["end"],
            })
        else:
            if low in peer_set:
                peer_mentions.append(raw_handle)
            else:
                unknown.append({
                    "raw": raw_handle,
                    "start": first_tok["start"],
                    "end": first_tok["end"],
                })

    prompt = _reconstruct_prompt(src, code_ranges, remove_ranges)
    return {
        "prompt": prompt,
        "mentions": mentions,
        "resolved": resolved,
        "model_ids": [str(m.get("id") or "") for m in resolved],
        "overflow": overflow,
        "ambiguous": ambiguous,
        "unknown": unknown,
        "peer_mentions": peer_mentions,
        "has_unresolved": bool(ambiguous or unknown),
    }


_ARENA_MENTIONS_JS = r"""(function(root) {
  'use strict';
  if (root && root.TinCanMentions) return;

  var MAX_ARENA_MODELS = 4;
  var NON_CHAT_PREFIXES = ['ronin/', 'rodin/', 'hyper3d/', 'worldlabs/'];
  var FENCED_CODE_RE = /```[\s\S]*?```/g;
  var INLINE_CODE_RE = /`[^`\n]+`/g;
  var MENTION_RE = /(?:^|(?<=[\s(\[{"'`,;]))@([\w.\-\/:]+)/g;
  var TRAILING_PUNCT_RE = /[.:,;!?]+$/;
  var MULTI_HSPACE_RE = /[ \t]{2,}/g;
  var SPACE_BEFORE_PUNCT_RE = /[ \t]+([.,;:!?])/g;

  function shortModelName(modelOrId) {
    var raw = '';
    if (modelOrId && typeof modelOrId === 'object') {
      raw = modelOrId.id || modelOrId.model || modelOrId.upstream_id || '';
    } else if (modelOrId != null) {
      raw = String(modelOrId);
    }
    var cleaned = String(raw).trim().replace(/^@+/, '').replace(/\/+$/, '');
    if (!cleaned) return '';
    var idx = cleaned.lastIndexOf('/');
    return idx >= 0 ? cleaned.slice(idx + 1) : cleaned;
  }

  function _collectAliases(model) {
    var out = [];
    var seen = Object.create(null);
    function add(val) {
      if (val == null) return;
      if (Array.isArray(val)) {
        for (var i = 0; i < val.length; i++) add(val[i]);
        return;
      }
      var s = String(val).trim();
      var sl = s.toLowerCase();
      if (s && !seen[sl]) {
        seen[sl] = true;
        out.push(s);
      }
    }
    add(model.alias);
    add(model.aliases);
    add(model.secondary);
    return out;
  }

  function _isNonChatModel(mid, mmodel, mup) {
    var arr = [mid, mmodel, mup];
    for (var i = 0; i < arr.length; i++) {
      var cand = arr[i];
      if (!cand) continue;
      var low = cand.toLowerCase();
      for (var j = 0; j < NON_CHAT_PREFIXES.length; j++) {
        if (low.indexOf(NON_CHAT_PREFIXES[j]) === 0) return true;
      }
    }
    return false;
  }

  function mergeArenaModels() {
    var merged = [];
    var byKey = Object.create(null);

    for (var li = 0; li < arguments.length; li++) {
      var lst = arguments[li];
      if (!lst || typeof lst[Symbol.iterator] !== 'function') continue;
      var arr = Array.isArray(lst) ? lst : Array.from(lst);
      for (var mi = 0; mi < arr.length; mi++) {
        var rawM = arr[mi];
        if (!rawM || typeof rawM !== 'object') continue;
        var mid = String(rawM.id || rawM.model || '').trim();
        var mmodel = String(rawM.model || '').trim();
        var mup = String(rawM.upstream_id || '').trim();
        var msec = String(rawM.secondary || '').trim();
        if (!mid || _isNonChatModel(mid, mmodel, mup)) continue;

        var canonicalKeys = [];
        var keySeen = Object.create(null);
        var rawKeys = [mid, mmodel, mup, msec];
        for (var ki = 0; ki < rawKeys.length; ki++) {
          var kl = rawKeys[ki].toLowerCase();
          if (kl && !keySeen[kl]) {
            keySeen[kl] = true;
            canonicalKeys.push(kl);
          }
        }

        var existing = null;
        for (var ei = 0; ei < canonicalKeys.length; ei++) {
          if (byKey[canonicalKeys[ei]]) {
            existing = byKey[canonicalKeys[ei]];
            break;
          }
        }

        var incomingAliases = _collectAliases(rawM);
        var aliasLowSet = Object.create(null);
        for (var ai = 0; ai < incomingAliases.length; ai++) {
          aliasLowSet[incomingAliases[ai].toLowerCase()] = true;
        }
        var extras = [mid, mmodel, mup];
        for (var xi = 0; xi < extras.length; xi++) {
          var ex = extras[xi];
          if (ex && !aliasLowSet[ex.toLowerCase()]) {
            aliasLowSet[ex.toLowerCase()] = true;
            incomingAliases.push(ex);
          }
        }

        if (!existing) {
          var entry = Object.assign({}, rawM);
          entry.id = mid;
          var entryIdLow = mid.toLowerCase();
          var aliases = [];
          var seenAliases = Object.create(null);
          seenAliases[entryIdLow] = true;
          for (var ia = 0; ia < incomingAliases.length; ia++) {
            var a = incomingAliases[ia];
            var al = a.toLowerCase();
            if (!seenAliases[al]) {
              seenAliases[al] = true;
              aliases.push(a);
            }
          }
          entry.aliases = aliases;
          merged.push(entry);
          for (var bi = 0; bi < canonicalKeys.length; bi++) {
            byKey[canonicalKeys[bi]] = entry;
          }
        } else {
          var exIdLow = String(existing.id || '').toLowerCase();
          var exAliases = Array.isArray(existing.aliases) ? existing.aliases.slice() : [];
          var seenEx = Object.create(null);
          seenEx[exIdLow] = true;
          for (var ea = 0; ea < exAliases.length; ea++) {
            seenEx[String(exAliases[ea]).toLowerCase()] = true;
          }
          for (var na = 0; na < incomingAliases.length; na++) {
            var candA = incomingAliases[na];
            var candAL = candA.toLowerCase();
            if (!seenEx[candAL]) {
              seenEx[candAL] = true;
              exAliases.push(candA);
            }
          }
          existing.aliases = exAliases;
          if (!existing.model && mmodel) existing.model = mmodel;
          if (!existing.upstream_id && mup) existing.upstream_id = mup;
          if (!existing.secondary && msec) existing.secondary = msec;
          var metaKeys = ['name', 'provider', 'gateway', 'category', 'description', 'pricing', 'context_length'];
          for (var mk = 0; mk < metaKeys.length; mk++) {
            var mkey = metaKeys[mk];
            if (!existing[mkey] && rawM[mkey] != null) existing[mkey] = rawM[mkey];
          }
          for (var b2 = 0; b2 < canonicalKeys.length; b2++) {
            byKey[canonicalKeys[b2]] = existing;
          }
        }
      }
    }
    return merged;
  }

  function _maskCodeSpans(text) {
    var buf = text.split('');
    var ranges = [];
    var m;

    FENCED_CODE_RE.lastIndex = 0;
    while ((m = FENCED_CODE_RE.exec(text)) !== null) {
      var fs = m.index;
      var fe = fs + m[0].length;
      ranges.push([fs, fe]);
      for (var i = fs; i < fe; i++) buf[i] = ' ';
    }

    var afterFenced = buf.join('');
    INLINE_CODE_RE.lastIndex = 0;
    while ((m = INLINE_CODE_RE.exec(afterFenced)) !== null) {
      var is = m.index;
      var ie = is + m[0].length;
      ranges.push([is, ie]);
      for (var j = is; j < ie; j++) buf[j] = ' ';
    }

    ranges.sort(function(a, b) { return a[0] - b[0]; });
    return { masked: buf.join(''), codeRanges: ranges };
  }

  function _cleanProseChunk(chunk) {
    return chunk.replace(MULTI_HSPACE_RE, ' ').replace(SPACE_BEFORE_PUNCT_RE, '$1');
  }

  function _reconstructPrompt(text, codeRanges, removeRanges) {
    if (!removeRanges.length) return text.trim();
    var sortedRemoves = removeRanges.slice().sort(function(a, b) { return a[0] - b[0]; });
    var sortedCodes = codeRanges.slice().sort(function(a, b) { return a[0] - b[0]; });
    var segments = [];
    var pos = 0;
    var ci = 0;
    var ri = 0;
    var n = text.length;
    var nc = sortedCodes.length;
    var nr = sortedRemoves.length;

    function pushProse(s) {
      if (!s) return;
      if (segments.length && !segments[segments.length - 1][0]) {
        segments[segments.length - 1][1] += s;
      } else {
        segments.push([false, s]);
      }
    }

    while (pos < n) {
      var nextCode = ci < nc ? sortedCodes[ci] : null;
      var nextRem = ri < nr ? sortedRemoves[ri] : null;
      if (!nextCode && !nextRem) {
        pushProse(text.slice(pos));
        break;
      }
      if (nextCode && (!nextRem || nextCode[0] <= nextRem[0])) {
        if (pos < nextCode[0]) pushProse(text.slice(pos, nextCode[0]));
        segments.push([true, text.slice(nextCode[0], nextCode[1])]);
        pos = nextCode[1];
        ci++;
      } else {
        if (pos < nextRem[0]) pushProse(text.slice(pos, nextRem[0]));
        pos = Math.max(pos, nextRem[1]);
        ri++;
        var lastSeg = segments.length ? segments[segments.length - 1] : null;
        var atLineStart = !lastSeg || lastSeg[1].charAt(lastSeg[1].length - 1) === '\n';
        if (atLineStart) {
          while (pos < n && (text.charAt(pos) === ' ' || text.charAt(pos) === '\t')) {
            if (ri < nr && pos >= sortedRemoves[ri][0]) break;
            pos++;
          }
        }
      }
    }

    var out = [];
    for (var i = 0; i < segments.length; i++) {
      out.push(segments[i][0] ? segments[i][1] : _cleanProseChunk(segments[i][1]));
    }
    return out.join('').trim();
  }

  function _parseMentionsInternal(text) {
    var src = text == null ? '' : String(text);
    if (!src) return { mentions: [], tokens: [], prompt: '', codeRanges: [] };

    var maskRes = _maskCodeSpans(src);
    var masked = maskRes.masked;
    var codeRanges = maskRes.codeRanges;
    var tokens = [];
    var mentions = [];
    var seenLow = Object.create(null);
    var removeRanges = [];
    var m;

    MENTION_RE.lastIndex = 0;
    while ((m = MENTION_RE.exec(masked)) !== null) {
      var rawFull = m[1];
      var start = m.index;
      var end = start + 1 + rawFull.length;
      var stripped = rawFull.replace(TRAILING_PUNCT_RE, '');
      var stripLen = rawFull.length - stripped.length;
      end -= stripLen;
      if (!stripped) continue;
      tokens.push({ raw: stripped, start: start, end: end });
      removeRanges.push([start, end]);
      var low = stripped.toLowerCase();
      if (!seenLow[low]) {
        seenLow[low] = true;
        mentions.push(stripped);
      }
    }

    var prompt = _reconstructPrompt(src, codeRanges, removeRanges);
    return { mentions: mentions, tokens: tokens, prompt: prompt, codeRanges: codeRanges };
  }

  function parseMentions(text) {
    var res = _parseMentionsInternal(text);
    return {
      mentions: res.mentions,
      tokens: res.tokens,
      prompt: res.prompt
    };
  }

  function _modelFields(m) {
    var mid = String(m.id || '').trim().toLowerCase();
    var mmodel = String(m.model || '').trim().toLowerCase();
    var mup = String(m.upstream_id || '').trim().toLowerCase();
    var rawAliases = _collectAliases(m);
    var aliases = [];
    for (var i = 0; i < rawAliases.length; i++) aliases.push(rawAliases[i].toLowerCase());
    var idents = [mid, mmodel, mup].concat(aliases);
    var lastSegs = [];
    var seenSegs = Object.create(null);
    for (var j = 0; j < idents.length; j++) {
      var ident = idents[j];
      if (!ident) continue;
      var slashIdx = ident.lastIndexOf('/');
      var seg = slashIdx >= 0 ? ident.slice(slashIdx + 1) : ident;
      if (seg && !seenSegs[seg]) {
        seenSegs[seg] = true;
        lastSegs.push(seg);
      }
    }
    return { mid: mid, mmodel: mmodel, mup: mup, aliases: aliases, lastSegs: lastSegs };
  }

  function resolveMention(raw, models) {
    var rawClean = String(raw == null ? '' : raw).trim().replace(/^@+/, '');
    var q = rawClean.toLowerCase();
    if (!q || !Array.isArray(models) || !models.length) {
      return { raw: rawClean, status: 'unknown', model: null, model_id: null, candidates: [] };
    }

    var tier1 = [];
    var tier2 = [];
    var tier3 = [];
    var tier4 = [];
    var hasSlash = q.indexOf('/') !== -1;

    for (var i = 0; i < models.length; i++) {
      var m = models[i];
      if (!m || typeof m !== 'object') continue;
      var f = _modelFields(m);
      if (!f.mid && !f.mmodel && !f.mup) continue;

      if (q === f.mid || (f.mmodel && q === f.mmodel) || (f.mup && q === f.mup)) {
        tier1.push(m);
        continue;
      }
      if (f.aliases.indexOf(q) !== -1) {
        tier2.push(m);
        continue;
      }
      var prefixHit = false;
      for (var p = 0; p < f.lastSegs.length; p++) {
        if (f.lastSegs[p].indexOf(q) === 0) {
          prefixHit = true;
          break;
        }
      }
      if (prefixHit) {
        tier3.push(m);
        continue;
      }
      var subHit = false;
      if (hasSlash) {
        if (
          f.mid.indexOf(q) !== -1 ||
          (f.mmodel && f.mmodel.indexOf(q) !== -1) ||
          (f.mup && f.mup.indexOf(q) !== -1)
        ) {
          subHit = true;
        } else {
          for (var a = 0; a < f.aliases.length; a++) {
            if (f.aliases[a].indexOf(q) !== -1) { subHit = true; break; }
          }
        }
      } else {
        for (var s = 0; s < f.lastSegs.length; s++) {
          if (f.lastSegs[s].indexOf(q) !== -1) {
            subHit = true;
            break;
          }
        }
      }
      if (subHit) tier4.push(m);
    }

    var tiers = [tier1, tier2, tier3, tier4];
    for (var t = 0; t < tiers.length; t++) {
      var matches = tiers[t];
      if (matches.length === 1) {
        var chosen = matches[0];
        return {
          raw: rawClean,
          status: 'resolved',
          model: chosen,
          model_id: chosen.id != null ? chosen.id : null,
          candidates: [chosen]
        };
      }
      if (matches.length > 1) {
        return {
          raw: rawClean,
          status: 'ambiguous',
          model: null,
          model_id: null,
          candidates: matches
        };
      }
    }

    return { raw: rawClean, status: 'unknown', model: null, model_id: null, candidates: [] };
  }

  function resolvePromptMentions(text, models, options) {
    var src = text == null ? '' : String(text);
    var opts = options && typeof options === 'object' ? options : {};
    var rawMax = opts.maxModels !== undefined ? opts.maxModels : opts.max_models;
    var limit = rawMax == null ? MAX_ARENA_MODELS : Math.max(0, Number(rawMax) | 0);
    var rawPeers = opts.knownPeerHandles !== undefined ? opts.knownPeerHandles : opts.known_peer_handles;
    var rawBindings = opts.bindings;

    var parsed = _parseMentionsInternal(src);
    var peerSet = Object.create(null);
    if (rawPeers && typeof rawPeers[Symbol.iterator] === 'function') {
      var peerArr = Array.isArray(rawPeers) ? rawPeers : Array.from(rawPeers);
      for (var pi = 0; pi < peerArr.length; pi++) {
        var ph = String(peerArr[pi] == null ? '' : peerArr[pi]).trim().replace(/^@+/, '').toLowerCase();
        if (ph) peerSet[ph] = true;
      }
    }

    var bindMap = Object.create(null);
    if (rawBindings && typeof rawBindings === 'object') {
      var bKeys = Object.keys(rawBindings);
      for (var bi = 0; bi < bKeys.length; bi++) {
        var bk = String(bKeys[bi]).trim().replace(/^@+/, '').toLowerCase();
        var bv = String(rawBindings[bKeys[bi]] == null ? '' : rawBindings[bKeys[bi]]).trim();
        if (bk && bv) bindMap[bk] = bv;
      }
    }

    var modelList = Array.isArray(models) ? models : [];
    var modelById = Object.create(null);
    for (var mi = 0; mi < modelList.length; mi++) {
      var mm = modelList[mi];
      if (!mm || typeof mm !== 'object') continue;
      var mKeys = [mm.id, mm.model, mm.upstream_id];
      for (var mki = 0; mki < mKeys.length; mki++) {
        var mks = String(mKeys[mki] == null ? '' : mKeys[mki]).trim().toLowerCase();
        if (mks && !modelById[mks]) modelById[mks] = mm;
      }
    }

    var tokensByLow = Object.create(null);
    var orderedLows = [];
    for (var ti = 0; ti < parsed.tokens.length; ti++) {
      var tok = parsed.tokens[ti];
      var tlow = tok.raw.toLowerCase();
      if (!tokensByLow[tlow]) {
        tokensByLow[tlow] = [];
        orderedLows.push(tlow);
      }
      tokensByLow[tlow].push(tok);
    }

    var resolved = [];
    var overflow = [];
    var seenModelIds = Object.create(null);
    var ambiguous = [];
    var unknown = [];
    var peerMentions = [];
    var removeRanges = [];

    for (var oi = 0; oi < orderedLows.length; oi++) {
      var low = orderedLows[oi];
      var toks = tokensByLow[low];
      var firstTok = toks[0];
      var rawHandle = firstTok.raw;

      var res = null;
      if (bindMap[low]) {
        var boundTarget = bindMap[low];
        var boundModel = modelById[boundTarget.toLowerCase()];
        if (boundModel) {
          res = {
            raw: rawHandle,
            status: 'resolved',
            model: boundModel,
            model_id: boundModel.id != null ? boundModel.id : null,
            candidates: [boundModel]
          };
        }
      }
      if (!res) res = resolveMention(rawHandle, modelList);

      if (res.status === 'resolved' && res.model) {
        var m = res.model;
        var midLow = String(m.id || res.model_id || '').toLowerCase();
        if (midLow && !seenModelIds[midLow]) {
          seenModelIds[midLow] = true;
          if (resolved.length < limit) resolved.push(m);
          else overflow.push(m);
        }
        for (var rj = 0; rj < toks.length; rj++) {
          removeRanges.push([toks[rj].start, toks[rj].end]);
        }
      } else if (res.status === 'ambiguous') {
        ambiguous.push({
          raw: rawHandle,
          candidates: res.candidates,
          start: firstTok.start,
          end: firstTok.end
        });
      } else {
        if (peerSet[low]) {
          peerMentions.push(rawHandle);
        } else {
          unknown.push({
            raw: rawHandle,
            start: firstTok.start,
            end: firstTok.end
          });
        }
      }
    }

    var prompt = _reconstructPrompt(src, parsed.codeRanges, removeRanges);
    var modelIds = [];
    for (var ri = 0; ri < resolved.length; ri++) {
      modelIds.push(String(resolved[ri].id || ''));
    }

    return {
      prompt: prompt,
      mentions: parsed.mentions,
      resolved: resolved,
      model_ids: modelIds,
      overflow: overflow,
      ambiguous: ambiguous,
      unknown: unknown,
      peer_mentions: peerMentions,
      has_unresolved: Boolean(ambiguous.length || unknown.length)
    };
  }

  var api = {
    MAX_ARENA_MODELS: MAX_ARENA_MODELS,
    mergeArenaModels: mergeArenaModels,
    parseMentions: parseMentions,
    resolveMention: resolveMention,
    resolvePromptMentions: resolvePromptMentions,
    shortModelName: shortModelName
  };

  if (root) root.TinCanMentions = api;
})(typeof window !== 'undefined' ? window : (typeof globalThis !== 'undefined' ? globalThis : this));
"""


def render_arena_mentions_js() -> str:
    """Return idempotent IIFE JS attaching ``window.TinCanMentions``."""
    return _ARENA_MENTIONS_JS


__all__ = [
    "MAX_ARENA_MODELS",
    "MENTION_RE",
    "NON_CHAT_PREFIXES",
    "merge_arena_models",
    "parse_mentions",
    "render_arena_mentions_js",
    "resolve_mention",
    "resolve_prompt_mentions",
    "short_model_name",
]
