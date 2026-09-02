#!/usr/bin/env python3
"""Placeholder Detector - advisory on first hit, block on repeat."""
import sys
import json
import re
import time
import tempfile
from pathlib import Path

PATTERNS = [
    re.compile(r'\[\s*(?:TODO|TBD|FIXME)\s*[:\-]\s*(?:paste|insert|add|fill)[^\]]{0,80}\]',
               re.IGNORECASE),
    re.compile(r'\[\s*(?:paste|insert|add)\s+(?:here|manually|from)[^\]]{0,60}\]',
               re.IGNORECASE),
]

STRIKE_FILE = Path(tempfile.gettempdir()) / "gate_placeholder_strikes.json"
STRIKE_TTL = 14400

EXEMPT_PATH_FRAGMENTS = (
    "/gates/", "/hooks/", "/tests/", "/rules/", "/protocols/",
    "README", "CONTRIBUTING", ".template", ".example",
)


def _get_strikes():
    try:
        d = json.loads(STRIKE_FILE.read_text())
        if time.time() - d.get("ts", 0) > STRIKE_TTL:
            return 0
        return int(d.get("n", 0))
    except Exception:
        return 0


def _bump_strikes():
    n = _get_strikes() + 1
    try:
        STRIKE_FILE.write_text(json.dumps({"n": n, "ts": time.time()}))
    except Exception:
        pass
    return n


def reset_strikes():
    """Reset the strike counter. Call at session start if needed."""
    try:
        STRIKE_FILE.unlink(missing_ok=True)
    except Exception:
        pass


def check_for_placeholders(tool_name, tool_input, max_strikes=2):
    """Returns (allowed: bool, reason: str). Escalates on repeat."""
    if tool_name not in ("Edit", "Write", "MultiEdit", "NotebookEdit"):
        return True, ""

    fp = (tool_input.get("file_path") or "").replace("\\", "/")
    if any(frag in fp for frag in EXEMPT_PATH_FRAGMENTS):
        return True, ""

    parts = [
        tool_input.get("new_string") or "",
        tool_input.get("content") or "",
        tool_input.get("new_source") or "",
    ]
    parts += [
        (e or {}).get("new_string") or ""
        for e in (tool_input.get("edits") or [])
    ]
    content = "\n".join(p for p in parts if p)
    if not content:
        return True, ""

    hits = []
    for pattern in PATTERNS:
        hits.extend(m.group(0) for m in pattern.finditer(content))
    if not hits:
        return True, ""

    strikes = _bump_strikes()
    preview = "; ".join(hits[:3])

    if strikes < max_strikes:
        return True, (f"WARNING: Placeholder detected: {preview}. "
                      f"Strike {strikes}/{max_strikes}. Next offense blocks.")

    return False, (f"Placeholder pattern (strike {strikes}): {preview}. "
                   f"Look up the data from project files.")


if __name__ == "__main__":
    try:
        data = json.load(sys.stdin)
    except Exception:
        sys.exit(0)
    ok, reason = check_for_placeholders(
        data.get("tool_name", ""),
        data.get("tool_input", {}),
    )
    if reason and ok:
        print(reason, file=sys.stderr)
    if not ok:
        print(f"BLOCK: {reason}", file=sys.stderr)
        sys.exit(2)
