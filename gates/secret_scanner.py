#!/usr/bin/env python3
"""Secret Leak Scanner - blocks commands containing likely secrets."""
import sys
import json
import re

SECRET_PATTERNS = [
    re.compile(r'(?:api[_-]?key|secret|token|password)\s*=\s*["\'][^"\']{8,}["\']',
               re.IGNORECASE),
    re.compile(r'Bearer\s+[A-Za-z0-9\-._~+/]{20,}'),
    re.compile(r'sk-[A-Za-z0-9]{20,}'),
    re.compile(r'ghp_[A-Za-z0-9]{36,}'),
    re.compile(r'xoxb-[0-9]{10,}'),
]


def check_for_secrets(tool_name, tool_input, extra_patterns=None):
    """Returns (allowed: bool, reason: str). Usable as import or CLI."""
    if tool_name != "Bash":
        return True, ""

    command = tool_input.get("command", "")
    patterns = SECRET_PATTERNS + (extra_patterns or [])

    for pattern in patterns:
        match = pattern.search(command)
        if match:
            preview = match.group(0)[:20] + "..."
            return False, (f"Possible secret in command: {preview}. "
                           f"Use environment variables instead.")
    return True, ""


if __name__ == "__main__":
    data = json.load(sys.stdin)
    ok, reason = check_for_secrets(
        data.get("tool_name", ""),
        data.get("tool_input", {})
    )
    if not ok:
        print(f"BLOCK: {reason}", file=sys.stderr)
        sys.exit(2)
