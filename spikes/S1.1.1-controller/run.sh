#!/usr/bin/env bash
# Spike S1.1.1 helper: runs spike_controller.py with the Python that has vgamepad.
# Uses $SPIKE_PYTHON if set (the venv's python.exe), else `python` (an activated venv).
# Usage: bash spikes/S1.1.1-controller/run.sh check|menu
exec "${SPIKE_PYTHON:-python}" "$(dirname "$0")/spike_controller.py" "$@"
