#!/bin/bash
# Example: Running gates as CLI scripts (for tools with pre-execution hooks).
# Pipe JSON to stdin, check exit code.

TOOL_JSON='{"tool_name": "Bash", "tool_input": {"command": "deploy --target production"}}'

echo "$TOOL_JSON" | python gates/deploy_gate.py
if [ $? -eq 2 ]; then
    echo "Gate blocked the action."
    exit 1
fi

echo "$TOOL_JSON" | python gates/secret_scanner.py
if [ $? -eq 2 ]; then
    echo "Gate blocked the action."
    exit 1
fi

echo "All gates passed. Executing..."
