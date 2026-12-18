#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
python -m scripts.seed_repo
python -m streamlit run src/app.py
