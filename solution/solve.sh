#!/usr/bin/env bash
# Reference solution entrypoint. Stands in for the agent during the
# oracle run: overwrites the buggy /app/simqueue/engine.py with the
# corrected implementation and leaves /app/simqueue in a state that
# must score reward 1.
set -eu
cp "$(dirname "$0")/reference_engine.py" /app/simqueue/engine.py
