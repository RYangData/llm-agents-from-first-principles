#!/usr/bin/env bash
# Placeholder linter — in a real skill this would run ruff, shellcheck,
# etc. It's here so the skill body can reference an executable resource
# and so the demo can show Level-3 script access.
set -euo pipefail

if [[ $# -lt 1 ]]; then
  echo "usage: lint.sh <file>" >&2
  exit 2
fi

file=$1
echo "[lint] checking $file"
case "$file" in
  *.py)  echo "[lint] would run: ruff check $file" ;;
  *.sh)  echo "[lint] would run: shellcheck $file" ;;
  *)     echo "[lint] no linter configured for $file" ;;
esac
