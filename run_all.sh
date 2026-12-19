#!/usr/bin/env bash
# One command: scored run -> evaluation -> sample calibration -> packaging.
# Usage (from the repository root):  ANTHROPIC_API_KEY=... bash code/run_all.sh
set -euo pipefail
cd "$(dirname "$0")/.."
python3 -m pip install -q -r code/requirements.txt || true
python3 code/main.py --requests dataset/sample_marketing_requests.csv --out code/runs/sample_output.csv --traces code/runs/sample_traces
python3 code/main.py                                   # -> ./output.csv (+ code/traces)
python3 code/evaluation/main.py                        # -> code/evaluation/{evaluation,usage_report}.md
python3 code/evaluation/reference_check.py code/runs/sample_output.csv dataset/sample_output.csv
python3 code/package.py                                # -> code.zip, chat_transcript.zip
