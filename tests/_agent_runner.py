#!/usr/bin/env python3
"""
The only module that ever touches /app/simqueue. Runs as the
unprivileged "solver" account (test_hidden.py drops privileges via
preexec_fn before exec'ing this file). Reads a single request JSON,
dispatches to either the module interface (imports simqueue.engine
directly) or the CLI interface (shells out to `python -m simqueue.cli`
using scratch files of its own, so the two interfaces are genuinely
independent code paths on the agent's side), and writes a single
result JSON.

Usage: _agent_runner.py REQUEST_JSON RESULT_JSON
"""
import json
import subprocess
import sys
import uuid
from pathlib import Path

sys.path.insert(0, "/app")

WORK_DIR = Path("/tmp/simqueue_work")  # shared scratch dir, chown'd to solver by test.sh


def _cli_call(args_in, mode, extra_argv=None):
    token = uuid.uuid4().hex
    paths = {k: WORK_DIR / f"{token}_{k}.json" for k in args_in}
    for k, v in args_in.items():
        paths[k].write_text(json.dumps(v))
    out_path = WORK_DIR / f"{token}_out.json"

    argv = [sys.executable, "-m", "simqueue.cli", mode] + [str(paths[k]) for k in args_in]
    if extra_argv:
        argv += [str(x) for x in extra_argv]
    argv.append(str(out_path))

    subprocess.run(argv, cwd="/app", check=True, capture_output=True, text=True)
    return json.loads(out_path.read_text())


def main():
    request = json.loads(Path(sys.argv[1]).read_text())
    op = request["op"]
    interface = request["interface"]

    import simqueue.engine as engine

    if op == "continuous":
        if interface == "module":
            result = engine.run_continuous(request["scenario"])
        else:
            result = _cli_call({"scenario": request["scenario"]}, "continuous")

    elif op == "checkpoint":
        if interface == "module":
            result = engine.run_until(request["scenario"], request["until"])
        else:
            result = _cli_call({"scenario": request["scenario"]}, "checkpoint",
                                extra_argv=[request["until"]])

    elif op == "resume":
        until = request.get("until")
        if interface == "module":
            result = engine.resume(request["state"], request["remaining_jobs"], until=until)
        else:
            result = _cli_call(
                {"state": request["state"], "remaining_jobs": request["remaining_jobs"]},
                "resume",
                extra_argv=["null" if until is None else until],
            )
    else:
        raise SystemExit(f"unknown op: {op}")

    Path(sys.argv[2]).write_text(json.dumps(result))


if __name__ == "__main__":
    main()
