#!/usr/bin/env python3
"""Deploy Target Gate - blocks deploys to unauthorized environments."""
import sys
import json
import re
import shlex
from pathlib import Path


# --- Customize these for your stack ---

DEPLOY_VERBS = {"deploy", "publish", "release"}

PUSH_TOOLS = {"docker"}

NOT_A_DEPLOY_HEADS = {
    "git", "grep", "rg", "cat", "less", "echo",
    "awk", "sed", "find", "ls", "vim", "code",
}

TARGET_FLAGS = {
    "--target", "--env", "--stage",
}

# --- End customization ---

SEGMENT_SPLIT = re.compile(r"&&|\|\||[;&|\n]")


def _segments(command):
    return [s.strip() for s in SEGMENT_SPLIT.split(command) if s.strip()]


def _tokenize(command):
    try:
        raw = shlex.split(command, posix=False)
    except ValueError:
        raw = command.split()
    return [t.strip().strip('"').strip("'") for t in raw if t.strip()]


def _is_deploy(tokens):
    if not tokens:
        return False
    if tokens[0].lower() in NOT_A_DEPLOY_HEADS:
        return False
    for i, tok in enumerate(tokens[:4]):
        t = tok.lower()
        if t in DEPLOY_VERBS:
            return True
        if t == "push" and i > 0 and tokens[i - 1].lower() in PUSH_TOOLS:
            return True
    return False


def _extract_targets(tokens):
    targets = []
    for i, tok in enumerate(tokens):
        if "=" in tok:
            key, _, val = tok.partition("=")
            if key in TARGET_FLAGS and val:
                targets.append(val.strip('"').strip("'"))
        elif tok in TARGET_FLAGS and i + 1 < len(tokens):
            if not tokens[i + 1].startswith("-"):
                targets.append(tokens[i + 1])
    return targets


def _find_allowlist(command, explicit=None):
    if explicit:
        return Path(explicit)
    m = (re.search(r'(?:cd|pushd)\s+"([^"]+)"', command) or
         re.search(r"(?:cd|pushd)\s+(\S+)", command))
    search_dirs = []
    if m and m.group(1).strip():
        search_dirs.append(Path(m.group(1).strip()))
    search_dirs.append(Path.cwd())
    for d in search_dirs:
        for candidate in [d] + list(d.parents)[:3]:
            f = candidate / ".deploy-targets"
            if f.is_file():
                return f
    return Path(".deploy-targets")


def _check_segment(segment, full_command, allowlist_path):
    tokens = _tokenize(segment)

    if not _is_deploy(tokens):
        return True, ""

    targets = _extract_targets(tokens)

    if not targets:
        return False, (
            "Deploy command has no target flag. "
            f"Add one of {', '.join(sorted(TARGET_FLAGS))} with a value "
            "listed in .deploy-targets."
        )

    ap = _find_allowlist(full_command, allowlist_path)
    if not ap.is_file():
        return False, (
            "No .deploy-targets allowlist found. "
            "Create one with allowed target names, one per line."
        )

    try:
        raw = ap.read_text(encoding="utf-8-sig")
    except Exception as exc:
        return False, (
            f"Could not read {ap} ({exc.__class__.__name__}). "
            "Deploy blocked; fix the allowlist file."
        )

    allowed = {
        ln.strip().lower()
        for ln in raw.splitlines()
        if ln.strip() and not ln.strip().startswith("#")
    }

    for target in targets:
        if target.lower() not in allowed:
            return False, (
                f"Target '{target}' not in {ap}. "
                f"Allowed: {', '.join(sorted(allowed))}"
            )

    return True, ""


def check_deploy_target(tool_name, tool_input, allowlist_path=None):
    """Returns (allowed: bool, reason: str). Usable as import or CLI."""
    if tool_name != "Bash":
        return True, ""

    command = tool_input.get("command", "")

    for seg in _segments(command):
        ok, reason = _check_segment(seg, command, allowlist_path)
        if not ok:
            return False, reason

    return True, ""


if __name__ == "__main__":
    try:
        data = json.load(sys.stdin)
    except Exception:
        sys.exit(0)
    ok, reason = check_deploy_target(
        data.get("tool_name", ""),
        data.get("tool_input", {}),
    )
    if not ok:
        print(f"BLOCK: {reason}", file=sys.stderr)
        sys.exit(2)
