#!/usr/bin/env bash
set -euo pipefail
cd /workspace/lecture_12
# Use a clean interpreter, not Isaac's cu128 torch or LD_LIBRARY_PATH.
/isaac-sim/kit/python/bin/python3 -m venv runtime/ai_venv
runtime/ai_venv/bin/python -m pip install torch==2.10.0 torchvision==0.25.0 --index-url https://download.pytorch.org/whl/cu130
runtime/ai_venv/bin/python -m pip install -r config/ai-requirements.txt
runtime/ai_venv/bin/python -m pip freeze > results/measurements/ai_pip_freeze.txt
