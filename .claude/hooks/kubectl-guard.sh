#!/bin/bash
# kubectl-guard.sh — blocks destructive k8s commands without explicit approval.
# Reads the bash command from stdin as JSON: {"tool_input": {"command": "..."}}

INPUT=$(cat)
COMMAND=$(echo "$INPUT" | python3 -c "import sys,json; d=json.load(sys.stdin); print(d.get('tool_input',{}).get('command',''))" 2>/dev/null)

# Patterns that require explicit user approval
DESTRUCTIVE_PATTERNS=(
    "kubectl apply"
    "kubectl delete"
    "kubectl replace"
    "helm install"
    "helm upgrade"
    "helm uninstall"
    "helm delete"
)

for pattern in "${DESTRUCTIVE_PATTERNS[@]}"; do
    if echo "$COMMAND" | grep -q "$pattern"; then
        echo "⛔ BLOCKED: '$pattern' requires explicit user approval." >&2
        echo "" >&2
        echo "Command to approve:" >&2
        echo "  $COMMAND" >&2
        echo "" >&2
        echo "Reply 'approved' or 'go ahead' to run this command." >&2
        exit 2  # exit 2 = block the tool call
    fi
done

exit 0
