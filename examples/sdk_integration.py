"""Example: Using gates as Python imports in an SDK-based agent."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from gates import check_deploy_target, check_for_secrets, check_for_placeholders

GATES = [check_deploy_target, check_for_secrets, check_for_placeholders]


def run_tool_with_gates(tool_name, tool_input, execute_fn):
    """Run all gates before executing a tool call.

    Args:
        tool_name: The tool being called (e.g. "Bash", "Edit", "Write")
        tool_input: Dict with the tool's parameters
        execute_fn: Your actual tool execution function

    Returns:
        Tool result on success, or a BLOCKED message string.
    """
    for gate in GATES:
        ok, reason = gate(tool_name, tool_input)
        if not ok:
            return f"BLOCKED: {reason}"
        if reason:
            print(f"ADVISORY: {reason}")
    return execute_fn(tool_name, tool_input)


if __name__ == "__main__":
    def mock_execute(name, inp):
        return f"Executed {name}: {inp}"

    result = run_tool_with_gates(
        "Bash",
        {"command": "deploy --target production"},
        mock_execute,
    )
    print(result)

    result = run_tool_with_gates(
        "Bash",
        {"command": "echo hello"},
        mock_execute,
    )
    print(result)
