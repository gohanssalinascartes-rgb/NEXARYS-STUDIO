#!/usr/bin/env bash
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
installer=$(mktemp)
trap 'rm -f "$installer"' EXIT
curl -fsSL https://raw.githubusercontent.com/Alishahryar1/free-claude-code/main/scripts/install.sh -o "$installer"
echo 'Review the upstream installer before executing:'
echo "$installer"
read -r -p 'Install Free Claude Code? [y/N] ' answer
[[ "$answer" == y || "$answer" == Y ]] || exit 0
sh "$installer"
echo 'Open a new terminal, run fcc-server, configure a provider in Admin, then run fcc-claude from the repository root.'
