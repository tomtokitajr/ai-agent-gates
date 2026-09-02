# ai-agent-gates

```
         +---+    +---+    +---+
model >--| 1 |-->-| 2 |-->-| 3 |-->- tool
         +---+    +---+    +---+
          |        |        |
        BLOCK    BLOCK    BLOCK
```

![Python 3.8+](https://img.shields.io/badge/python-3.8%2B-blue)
![License MIT](https://img.shields.io/badge/license-MIT-green)
![Dependencies 0](https://img.shields.io/badge/dependencies-0-brightgreen)

Pre-action gates for AI agents. Mechanical enforcement, not behavioral suggestions.

> *They don't degrade over long sessions. They can't be talked past.*

Standalone Python gates that intercept tool calls before execution and block unsafe actions. Zero dependencies. Works as Python imports (SDK agents) or as Claude Code pre-tool hooks.

32 tests, no pytest required: `python tests/test_gates.py`

## Why These Exist

Each gate traces to a specific production incident:

```
  INCIDENT                                    GATE
  ==========================================  ==========================
  >>> 54 files, one missing flag              gates/deploy_gate.py
      from the wrong environment

  >>> A debugging session almost leaked        gates/secret_scanner.py
      an API key into the agent transcript

  >>> The AI deferred a data lookup it         gates/placeholder_detector.py
      could have done itself
```

These gates were extracted from a production AI operations system that has run daily for over a year across 40+ projects. Telling your AI agent "be careful" in a system prompt works until context compression wipes the instruction, or the model decides its confidence outweighs your caution. Pre-action gates run outside the model.

## Gates Included

```
  +--[ deploy_gate.py ]------------------------------------+
  |                                                        |
  |  Blocks deploys to unauthorized environments.          |
  |  Detects missing target flags, validates against       |
  |  an allowlist, handles chained commands per-segment.   |
  |                                                        |
  +--------------------------------------------------------+

  +--[ secret_scanner.py ]---------------------------------+
  |                                                        |
  |  Catches hardcoded secrets in commands AND file writes. |
  |  12 pattern families including API keys, bearer        |
  |  tokens, AWS, GitHub PATs, private key blocks.         |
  |  Env-var references pass through.                      |
  |                                                        |
  +--------------------------------------------------------+

  +--[ placeholder_detector.py ]---------------------------+
  |                                                        |
  |  Catches TODO/TBD/FIXME placeholder patterns in edits. |
  |  Progressive escalation: warning on first offense,     |
  |  hard block on repeat. TTL-based strike counter.       |
  |                                                        |
  +--------------------------------------------------------+
```

Every gate returns `(allowed: bool, reason: str)`.

## Quick Start

### As Python imports (SDK agents)

```python
from gates import check_deploy_target, check_for_secrets

ok, reason = check_for_secrets(
    "Bash",
    {"command": "curl -H 'Authorization: Bearer sk-live-4f9a2c7e1b8d3a6f0c5e'"},
)
if not ok:
    print(f"Blocked: {reason}")
    # >>> Blocked: Possible secret in bash content (pattern: openai-key, col 41).
    #     Use environment variables instead.
```

See `examples/sdk_integration.py` for a full wrapper that chains all three gates.

### As CLI scripts (hook-based agents)

```bash
echo '{"tool_name":"Bash","tool_input":{"command":"deploy --source-dir app/"}}' \
  | python gates/deploy_gate.py
# Exit code 0 = allow, 2 = block (reason on stderr)
# >>> BLOCK: Deploy command has no target flag.
```

See `examples/cli_wrapper.sh` for the full pattern.

## Setup

```bash
git clone https://github.com/tomtokitajr/ai-agent-gates.git
cd ai-agent-gates
cp .deploy-targets.example .deploy-targets
# Edit .deploy-targets with your allowed environments
```

No `pip install`. No dependencies. Python 3.8+ standard library only.

Targets are compared as literal strings. `--target $ENV` will be blocked; resolve variables before the deploy call or add the resolved names to `.deploy-targets`.

## The Gate Contract

Every gate follows the same interface:

```
  INPUT   tool_name (str) + tool_input (dict)
            |
            v
  OUTPUT  (allowed: bool, reason: str)
            |
            +---> allowed=True,  reason=""          pass silently
            +---> allowed=True,  reason="WARNING.." pass with advisory
            +---> allowed=False, reason="..."       hard block
```

Build your own gates by following this contract. They compose naturally: chain them in sequence, first block stops the chain.

## Customization

Each gate has a `# --- Customize these for your stack ---` section at the top. Edit the patterns, verbs, and flags to match your deploy toolchain. The defaults are generic starting points.

For platform-specific enforcement (Salesforce deploy guards, Kubernetes context enforcers), see the companion repos or fork this one.

## Writing Your Own Gate

```python
import re

DESTRUCTIVE = re.compile(r'\brm\s+(-[a-zA-Z]*r[a-zA-Z]*f|-[a-zA-Z]*f[a-zA-Z]*r)\b')

def check_destructive(tool_name, tool_input):
    """Block recursive-force deletions."""
    if tool_name != "Bash":
        return True, ""
    command = tool_input.get("command", "")
    if DESTRUCTIVE.search(command):
        return False, "Recursive force-delete blocked."
    return True, ""
```

Add the CLI wrapper at the bottom if you need hook support:

```python
if __name__ == "__main__":
    import sys, json
    try:
        data = json.load(sys.stdin)
    except Exception:
        sys.exit(0)  # fail-open on malformed input
    ok, reason = check_destructive(
        data.get("tool_name", ""),
        data.get("tool_input", {}),
    )
    if not ok:
        print(f"BLOCK: {reason}", file=sys.stderr)
        sys.exit(2)
```

## Base Instructions

Each gate works better when your AI model knows the gate exists. Pair mechanical enforcement with behavioral guidance:

**Deploy gate:**
> Before any deploy, push, or publish command, verify the target matches the `.deploy-targets` allowlist. If the target isn't listed, stop and ask.

**Secret scanner:**
> Never embed API keys, tokens, or secrets directly in commands or file writes. Always use environment variables.

**Placeholder detector:**
> Never defer a data lookup with placeholder text when the data exists in project files. Search for it first.

## License

MIT

---

Built by [Tom Tokita](https://tokita.online). AI operations architect, Manila.

For the full story on why mechanical enforcement beats behavioral instructions, see [What Is Harness Engineering](https://tokita.online/what-is-harness-engineering/).
