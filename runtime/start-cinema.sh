#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../engines/kupkaprod"
exec .venv/bin/python -m uvicorn video_director_agent.web_app:app --host 127.0.0.1 --port 8000
