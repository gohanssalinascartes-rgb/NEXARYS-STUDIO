#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../engines/castcut"
exec npm run dev
