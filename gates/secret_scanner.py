#!/usr/bin/env python3
"""Secret Leak Scanner - blocks commands and file writes containing likely secrets."""
import sys
import json
import re

SECRET_PATTERNS = [
    ("generic-quoted-assignment",
     re.compile(r'(?:api[_-]?key|secret|token|password|passwd)\s*=\s*["\']([^"\']{8,})["\']',
                re.IGNORECASE)),
    ("generic-unquoted-assignment",
     re.compile(r'(?:api[_-]?key|secret|token|password|passwd)\s*=\s*'
                r'(?![\'"$])([A-Za-z0-9_\-]{12,})\b',
                re.IGNORECASE)),
    ("bearer-token",
     re.compile(r'(?:Authorization:\s*)?Bearer\s+[A-Za-z0-9\-._~+/]{20,}')),
    ("openai-key",
     re.compile(r'sk-[A-Za-z0-9]{20,}')),
    ("openai-project-key",
     re.compile(r'sk-proj-[A-Za-z0-9\-_]{20,}')),
    ("anthropic-key",
     re.compile(r'sk-ant-[A-Za-z0-9\-_]{20,}')),
    ("github-classic-pat",
     re.compile(r'gh[pousr]_[A-Za-z0-9]{36,}')),
    ("github-fine-pat",
     re.compile(r'github_pat_[A-Za-z0-9_]{60,}')),
    ("slack-token",
     re.compile(r'xox[baprs]-[A-Za-z0-9\-]{10,}')),
    ("aws-access-key",
     re.compile(r'AKIA[0-9A-Z]{16}')),
    ("google-api-key",
     re.compile(r'AIza[0-9A-Za-z_\-]{35}')),
    ("private-key-block",
     re.compile(r'-----BEGIN [A-Z ]*PRIVATE KEY-----')),
    ("connection-string-pwd",
     re.compile(r'(?:password|pwd)=([^\s;,&]{4,})', re.IGNORECASE)),
]

ENV_REF = re.compile(
    r'^(?:\$\{?\w+\}?|%\w+%|\$env:\w+|'
    r'os\.environ(?:\.get)?\([^)]*\)|os\.environ\[[^\]]*\]|'
    r'getenv\([^)]*\)|env\[[^\]]*\]|process\.env\.\w+)$',
    re.IGNORECASE,
)


def _is_env_ref(value):
    v = value.strip().strip('"').strip("'").strip('`').strip()
    return bool(ENV_REF.match(v))


def check_for_secrets(tool_name, tool_input, extra_patterns=None):
    """Returns (allowed: bool, reason: str). Usable as import or CLI."""
    if tool_name == "Bash":
        content = tool_input.get("command", "")
    elif tool_name in ("Write", "Edit", "MultiEdit", "NotebookEdit"):
        parts = [
            tool_input.get("content") or "",
            tool_input.get("new_string") or "",
            tool_input.get("new_source") or "",
        ]
        parts += [
            (e or {}).get("new_string") or ""
            for e in (tool_input.get("edits") or [])
        ]
        content = "\n".join(p for p in parts if p)
    else:
        return True, ""

    if not content:
        return True, ""

    patterns = list(SECRET_PATTERNS) + [
        (f"custom-{i}", p) for i, p in enumerate(extra_patterns or [])
    ]

    for name, pattern in patterns:
        match = pattern.search(content)
        if not match:
            continue
        captured = next((g for g in (match.groups() or ()) if g), "")
        if captured and _is_env_ref(captured):
            continue
        return False, (
            f"Possible secret in {tool_name.lower()} content "
            f"(pattern: {name}, col {match.start()}). "
            f"Use environment variables instead."
        )

    return True, ""


if __name__ == "__main__":
    try:
        data = json.load(sys.stdin)
    except Exception:
        sys.exit(0)
    ok, reason = check_for_secrets(
        data.get("tool_name", ""),
        data.get("tool_input", {}),
    )
    if not ok:
        print(f"BLOCK: {reason}", file=sys.stderr)
        sys.exit(2)
