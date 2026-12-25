#!/bin/bash
cd "$(dirname "$0")" || exit 1
export PATH="/opt/homebrew/opt/ffmpeg-full/bin:/usr/local/opt/ffmpeg-full/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"
[ -d .venv ] || python3.12 -m venv .venv || exit 1
source .venv/bin/activate && pip install -r requirements.txt -r requirements-ai.txt && python main.py
