#!/bin/bash
# secrets-scan.sh — scans content being written/edited for hardcoded credentials.
# Reads tool input from stdin as JSON.

INPUT=$(cat)

# Extract file path and content from Write or Edit tool input
FILE_PATH=$(echo "$INPUT" | python3 -c "
import sys, json
d = json.load(sys.stdin)
ti = d.get('tool_input', {})
print(ti.get('file_path', ti.get('path', '')))
" 2>/dev/null)

CONTENT=$(echo "$INPUT" | python3 -c "
import sys, json
d = json.load(sys.stdin)
ti = d.get('tool_input', {})
# Write tool uses 'content', Edit uses 'new_string'
print(ti.get('content', ti.get('new_string', '')))
" 2>/dev/null)

# Skip non-code files
case "$FILE_PATH" in
    *.md|*.txt|*.json|*.yaml|*.yml)
        # Allow REPLACE_WITH_* placeholders in yaml/json (agents.yaml pattern)
        if echo "$CONTENT" | grep -qiE "(REPLACE_WITH_|placeholder)"; then
            exit 0
        fi
        ;;
esac

# Patterns that suggest hardcoded secrets
FINDINGS=()

check_pattern() {
    local label="$1"
    local pattern="$2"
    if echo "$CONTENT" | grep -qiE "$pattern"; then
        FINDINGS+=("$label")
    fi
}

check_pattern "API key assignment"        "(api_key|api_secret|secret_key)\s*=\s*['\"][a-zA-Z0-9_\-]{16,}"
check_pattern "Bearer/token literal"      "(bearer|token)\s*=\s*['\"][a-zA-Z0-9_\-\.]{20,}"
check_pattern "Password literal"          "password\s*=\s*['\"][^'\"]{6,}"
check_pattern "Private key block"         "-----BEGIN (RSA |EC |OPENSSH )?PRIVATE KEY"
check_pattern "AWS access key"            "AKIA[0-9A-Z]{16}"
check_pattern "Google API key"            "AIza[0-9A-Za-z\-_]{35}"
check_pattern "GitHub token"              "gh[pousr]_[A-Za-z0-9]{36,}"
check_pattern "Twilio SID"               "AC[a-z0-9]{32}"
check_pattern "Slack webhook URL"         "hooks\.slack\.com/services/T[A-Z0-9]+/B[A-Z0-9]+"

if [ ${#FINDINGS[@]} -gt 0 ]; then
    echo "⚠️  Potential secret detected in: $FILE_PATH" >&2
    echo "" >&2
    for finding in "${FINDINGS[@]}"; do
        echo "  • $finding" >&2
    done
    echo "" >&2
    echo "Use os.getenv('VAR_NAME') instead of hardcoding values." >&2
    echo "If this is a false positive (e.g. test fixture, example), reply to confirm." >&2
    exit 2  # block until confirmed
fi

exit 0
