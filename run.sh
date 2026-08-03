#!/bin/bash
set -e
cd "$(dirname "$0")/backend"
pip install -q -r requirements.txt
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
