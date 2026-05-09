#!/usr/bin/env python3
"""Deploy Target Gate - blocks deploys to unauthorized targets."""
import sys
import json
from pathlib import Path


def check_deploy_target(tool_name, tool_input, allowlist_path=None):
    """Returns (allowed: bool, reason: str). Usable as import or CLI."""
    if tool_name != "Bash":
        return True, ""

    command = tool_input.get("command", "")
    deploy_keywords = ["deploy", "push", "publish"]
    if not any(kw in command.lower() for kw in deploy_keywords):
        return True, ""

    if allowlist_path is None:
        allowlist_path = Path(".deploy-targets")
    else:
        allowlist_path = Path(allowlist_path)

    if not allowlist_path.exists():
        return False, ("No .deploy-targets allowlist found. "
                       "Create one with allowed target names, one per line.")

    allowed = {
        line.strip().lower()
        for line in allowlist_path.read_text().splitlines()
        if line.strip() and not line.startswith("#")
    }

    parts = command.split()
    for i, part in enumerate(parts):
        if part in ("--target", "--target-org", "-o") and i + 1 < len(parts):
            target = parts[i + 1].lower()
            if target not in allowed:
                return False, (f"Target '{target}' not in .deploy-targets. "
                               f"Allowed: {', '.join(sorted(allowed))}")
            return True, ""

    return True, ""


if __name__ == "__main__":
    data = json.load(sys.stdin)
    ok, reason = check_deploy_target(
        data.get("tool_name", ""),
        data.get("tool_input", {})
    )
    if not ok:
        print(f"BLOCK: {reason}", file=sys.stderr)
        sys.exit(2)
