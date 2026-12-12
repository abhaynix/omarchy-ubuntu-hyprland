"""OTP / SMS verification code detection and auto-redaction.

Ported from omarchy-src/shell/plugins/notifications/Detect.js.
"""

import re
from typing import Dict, List, Tuple

MAX_BODY = 32768
MAX_CODES = 8
NEAR_BEFORE = 24
NEAR_AFTER = 72

CODE_WORDS = re.compile(
    r"\b(code|otp|one[\s-]?time|verification|verify|passcode|pin|2fa|two[\s-]factor|security key|confirm(?:ation)?)\b",
    re.IGNORECASE,
)
CODE_SHAPE = re.compile(
    r"(?:^|[^\w-])((?:[A-Za-z]-)?\d{2,4}[\s-]\d{2,5}|(?:[A-Za-z]-)?\d{4,8})(?![\w-])"
)
CODE_ALNUM = re.compile(r"(?:^|[^\w-])([A-Z0-9]{5,8})(?![\w-])")
YEAR_RE = re.compile(r"^(?:19|20)\d\d$")


def _is_product_name(text: str, at: int, word: str) -> bool:
    if word.lower() != "code" or not word[0].isupper():
        return False
    before_slice = text[max(0, at - 20) : at]
    m = re.search(r"([A-Za-z][\w.]*)\s+$", before_slice)
    if not m:
        return False
    prev = m.group(1)
    if not re.match(r"^([A-Z][a-z]+|[A-Z]{2,})$", prev):
        return False
    return not CODE_WORDS.search(prev)


def _keyword_windows(text: str) -> List[Tuple[int, int]]:
    out: List[Tuple[int, int]] = []
    for m in CODE_WORDS.finditer(text):
        if not _is_product_name(text, m.start(), m.group(0)):
            out.append((max(0, m.start() - NEAR_BEFORE), m.end() + NEAR_AFTER))
        if len(out) >= MAX_CODES:
            break
    return out


def detect_codes(text: str) -> List[Tuple[str, str]]:
    """Return list of (raw_match, normalized_code) pairs found near OTP keywords."""
    t = (text or "")[:MAX_BODY]
    spans = _keyword_windows(t)
    if not spans:
        return []

    results: List[Tuple[str, str]] = []
    seen = set()

    for m in CODE_SHAPE.finditer(t):
        raw = m.group(1)
        at = m.start(1)
        if not any(s <= at < e for s, e in spans):
            continue
        val = re.sub(r"^[A-Za-z]-", "", raw)
        val = re.sub(r"[\s-]", "", val)
        if len(val) < 4 or len(val) > 8 or YEAR_RE.match(val):
            continue
        if val not in seen:
            seen.add(val)
            results.append((raw, val))
        if len(results) >= MAX_CODES:
            return results

    if results:
        return results

    for m in CODE_ALNUM.finditer(t):
        raw = m.group(1)
        at = m.start(1)
        if not any(s <= at < e for s, e in spans):
            continue
        if any(c.isdigit() for c in raw) and any(c.isupper() for c in raw):
            if raw not in seen:
                seen.add(raw)
                results.append((raw, raw))
            if len(results) >= MAX_CODES:
                break

    return results


def _redact_text(text: str, pairs: List[Tuple[str, str]]) -> str:
    out = text
    for raw, norm in pairs:
        mask = "•" * len(norm)
        out = out.replace(raw, mask)
    return out


def scan_and_redact(summary: str, body: str) -> Dict[str, object]:
    """Detect OTP/SMS codes and return redacted summary/body plus extracted codes."""
    s = summary or ""
    b = body or ""
    combined = f"{s}\n{b}"
    pairs = detect_codes(combined)
    codes = [norm for _, norm in pairs]
    return {
        "has_otp": bool(codes),
        "primary_code": codes[0] if codes else "",
        "codes": codes,
        "redacted_summary": _redact_text(s, pairs) if pairs else s,
        "redacted_body": _redact_text(b, pairs) if pairs else b,
    }
