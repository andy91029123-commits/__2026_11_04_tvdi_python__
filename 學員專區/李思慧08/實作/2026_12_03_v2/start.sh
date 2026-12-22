#!/bin/sh
set -eu
cd "$(dirname "$0")"
if ! test -x .venv/bin/python; then
    python3.12 -m venv .venv
fi
if ! test -f .venv/gbp-ready; then
    .venv/bin/python -m pip install -r requirements.txt
    .venv/bin/python verify.py
    touch .venv/gbp-ready
fi
exec .venv/bin/python -m streamlit run streamlit_app.py --server.address localhost
