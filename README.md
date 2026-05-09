# ai-agent-gates

Pre-action gates for AI agents. Mechanical enforcement, not behavioral suggestions.

Three standalone Python gates that intercept tool calls before execution and block unsafe actions. Zero dependencies. Works as Python imports (SDK agents) or CLI scripts (hook-based agents). Tested with Claude and Gemini.

## The Problem

Telling your AI agent "be careful" in a system prompt works until context compression wipes the instruction, or the model decides its confidence outweighs your caution. Pre-action gates run outside the model. They don't degrade over long sessions. They can't be talked past.

## Gates Included

| Gate | What It Prevents | File |
|------|-----------------|------|
| **Deploy Target** | Deploys to unauthorized environments | `gates/deploy_gate.py` |
| **Secret Scanner** | Hardcoded API keys/tokens in commands | `gates/secret_scanner.py` |
| **Placeholder Detector** | AI deferring data lookup with "[TODO: paste X]" | `gates/placeholder_detector.py` |

Every gate returns `(allowed: bool, reason: str)`. The placeholder detector uses progressive escalation: warning on first offense, hard block on repeat.

## Quick Start

### As Python imports (SDK agents)

```python
from gates import check_deploy_target, check_for_secrets

ok, reason = check_for_secrets("Bash", {"command": "curl -H 'Bearer sk-abc123...'"})
if not ok:
    print(f"Blocked: {reason}")
```

See `examples/sdk_integration.py` for a full wrapper that chains all three gates.

### As CLI scripts (hook-based agents)

```bash
echo '{"tool_name":"Bash","tool_input":{"command":"deploy --target production"}}' \
  | python gates/deploy_gate.py
# Exit code 0 = allow, 2 = block (reason on stderr)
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

## The Gate Contract

Every gate follows the same interface:

**Input:** `tool_name` (str) + `tool_input` (dict)

**Output:** `(allowed: bool, reason: str)`

- `allowed=True, reason=""` : pass silently
- `allowed=True, reason="WARNING: ..."` : pass with advisory
- `allowed=False, reason="..."` : hard block

Build your own gates by following this contract. They compose naturally: chain them in sequence, first block stops the chain.

## Base Instructions

Each gate works better when your AI model knows the gate exists. Pair mechanical enforcement with behavioral guidance:

**Deploy gate:**
> Before any deploy, push, or publish command, verify the target matches the `.deploy-targets` allowlist. If the target isn't listed, stop and ask.

**Secret scanner:**
> Never embed API keys, tokens, or secrets directly in commands. Always use environment variables.

**Placeholder detector:**
> Never insert placeholder text like "[TODO: paste X]" when the data exists in project files. Search for it first.

## Writing Your Own Gate

```python
def check_something(tool_name, tool_input):
    """Your custom gate. Same contract as the included gates."""
    if tool_name != "Bash":
        return True, ""
    command = tool_input.get("command", "")
    if "rm -rf" in command:
        return False, "Destructive command blocked."
    return True, ""
```

Add the CLI wrapper at the bottom if you need hook support:

```python
if __name__ == "__main__":
    import sys, json
    data = json.load(sys.stdin)
    ok, reason = check_something(data.get("tool_name", ""), data.get("tool_input", {}))
    if not ok:
        print(f"BLOCK: {reason}", file=sys.stderr)
        sys.exit(2)
```

## Background

These gates were extracted from a production AI system running daily for 200+ sessions. Each one traces to a specific incident. The deploy gate exists because 54 files nearly went to the wrong environment. The secret scanner exists because a debugging session almost leaked an API key. The placeholder detector exists because the AI deferred a data lookup it could have done itself.

For the full story on why mechanical enforcement beats behavioral instructions, see [What Is Harness Engineering](https://tokita.online/what-is-harness-engineering/).

## License

MIT

---

Built by [Tom Tokita](https://tokita.online). AI operations architect, Manila.
