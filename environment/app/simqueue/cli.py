"""
python -m simqueue.cli continuous SCENARIO_JSON OUTPUT_JSON
python -m simqueue.cli checkpoint SCENARIO_JSON UNTIL OUTPUT_JSON
python -m simqueue.cli resume STATE_JSON REMAINING_JOBS_JSON UNTIL_OR_NULL OUTPUT_JSON
"""
import json
import sys

from . import engine


def _load(path):
    with open(path) as f:
        return json.load(f)


def _dump(obj, path):
    with open(path, "w") as f:
        json.dump(obj, f)


def main(argv):
    mode = argv[1]
    if mode == "continuous":
        scenario = _load(argv[2])
        result = engine.run_continuous(scenario)
        _dump(result, argv[3])
    elif mode == "checkpoint":
        scenario = _load(argv[2])
        until = float(argv[3])
        result = engine.run_until(scenario, until)
        _dump(result, argv[4])
    elif mode == "resume":
        state = _load(argv[2])
        remaining_jobs = _load(argv[3])
        until_raw = argv[4]
        until = None if until_raw == "null" else float(until_raw)
        result = engine.resume(state, remaining_jobs, until=until)
        _dump(result, argv[5])
    else:
        raise SystemExit(f"unknown mode: {mode}")


if __name__ == "__main__":
    main(sys.argv)
