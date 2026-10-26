"""
Hidden verifier tests for sim-checkpoint-fidelity.

Exercises the repaired package at /app/simqueue through BOTH required
public interfaces (module call and CLI). For every hidden scenario:
  1. run it continuously (module interface) and check the result
     structurally and against tests/independent_sim.py's independently
     computed ground truth (a genuinely different implementation --
     see that module's docstring);
  2. run the same scenario through its declared checkpoint chain
     (run_until, then one resume per further checkpoint, then a final
     resume(..., until=None)) and check that the stitched-together
     result matches the package's OWN continuous-mode result exactly
     (tests/checker.py's fidelity check).

Isolation: this file (and the pytest process running it) never imports
anything from /app and never calls simqueue code in-process. Every
invocation happens in a subprocess that has dropped privileges to the
unprivileged "solver" account before exec'ing _agent_runner.py, which
is the only module that ever touches /app/simqueue. A poisoned
engine.py therefore cannot observe or modify anything the root grading
process (this file, test.sh, /logs/verifier) owns.
"""
import json
import os
import pwd
import resource
import signal
import subprocess
import sys
import uuid
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))

import generator  # noqa: E402
import independent_sim  # noqa: E402
import checker  # noqa: E402

SOLVER_USER = "solver"
WORK_DIR = Path("/tmp/simqueue_work")
RUNNER = str(Path(__file__).parent / "_agent_runner.py")

INSTANCES = list(generator.hidden_instances())


def _drop_priv():
    """preexec_fn: drops this forked child from root to the unprivileged
    solver account before exec, clearing supplementary groups first, and
    puts it in its own process group so a timeout kill takes any
    children it spawned with it. Also caps memory, CPU time, process
    count, and output size, since nothing about the repaired package's
    behavior is trusted."""
    pw = pwd.getpwnam(SOLVER_USER)
    os.setgroups([])
    os.setgid(pw.pw_gid)
    os.setuid(pw.pw_uid)
    os.setsid()
    resource.setrlimit(resource.RLIMIT_AS, (2 * 1024 ** 3, 2 * 1024 ** 3))
    resource.setrlimit(resource.RLIMIT_CPU, (120, 120))
    resource.setrlimit(resource.RLIMIT_NPROC, (64, 64))
    resource.setrlimit(resource.RLIMIT_FSIZE, (64 * 1024 ** 2, 64 * 1024 ** 2))


def _run_op(interface, op, **fields):
    token = uuid.uuid4().hex
    req_path = WORK_DIR / f"{token}_req.json"
    res_path = WORK_DIR / f"{token}_res.json"
    request = {"op": op, "interface": interface}
    request.update(fields)
    req_path.write_text(json.dumps(request))
    os.chmod(req_path, 0o644)

    proc = subprocess.Popen(
        [sys.executable, RUNNER, str(req_path), str(res_path)],
        preexec_fn=_drop_priv,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    try:
        stdout, stderr = proc.communicate(timeout=300)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
        except ProcessLookupError:
            pass
        proc.communicate()
        raise

    if proc.returncode != 0:
        raise subprocess.CalledProcessError(proc.returncode, proc.args, stdout, stderr)
    return json.loads(res_path.read_text())


def _full_run(interface, scenario, checkpoints):
    """Run `scenario` both continuously and through its declared
    checkpoint chain (using `interface`), and return (ok, violations)
    covering structural validity, agreement with the independent
    ground truth, and checkpoint/resume fidelity."""
    cont = _run_op(interface, "continuous", scenario=scenario)["schedule"]
    ind = independent_sim.run_continuous_independent(scenario)["schedule"]
    ok1, v1 = checker.check_schedule_validity(scenario, cont)
    ok2, v2 = checker.check_against_independent(scenario, cont, ind)

    state = None
    accum = []
    prev_t = None
    for t in checkpoints:
        if state is None:
            out = _run_op(interface, "checkpoint", scenario=scenario, until=t)
        else:
            remaining = [j for j in scenario["jobs"] if j["arrival_time"] >= prev_t]
            out = _run_op(interface, "resume", state=state, remaining_jobs=remaining, until=t)
        accum += out["schedule"]
        state = out["state"]
        prev_t = t
    remaining = [j for j in scenario["jobs"] if j["arrival_time"] >= prev_t]
    final = _run_op(interface, "resume", state=state, remaining_jobs=remaining, until=None)
    accum += final["schedule"]

    ok3, v3 = checker.check_schedule_validity(scenario, accum)
    ok4, v4 = checker.check_fidelity(accum, cont)

    return (ok1 and ok2 and ok3 and ok4), (v1 + v2 + v3 + v4)


@pytest.mark.parametrize("name,spec", INSTANCES, ids=[n for n, _ in INSTANCES])
def test_module_interface_satisfies_contract(name, spec):
    ok, violations = _full_run("module", spec["scenario"], spec["checkpoints"])
    assert ok, f"{name}: {violations}"


def test_cli_interface_matches_module_interface():
    name, spec = INSTANCES[9]  # boundary-tie-1
    scenario, checkpoints = spec["scenario"], spec["checkpoints"]

    ok_cli, viol_cli = _full_run("cli", scenario, checkpoints)
    ok_mod, viol_mod = _full_run("module", scenario, checkpoints)
    assert ok_cli, f"CLI interface: {viol_cli}"
    assert ok_mod, f"module interface: {viol_mod}"

    cli_cont = sorted(_run_op("cli", "continuous", scenario=scenario)["schedule"], key=lambda r: r["id"])
    mod_cont = sorted(_run_op("module", "continuous", scenario=scenario)["schedule"], key=lambda r: r["id"])
    assert cli_cont == mod_cont, "CLI and module interfaces disagree on identical input"


def test_determinism():
    name, spec = INSTANCES[3]  # chained-cross
    scenario, checkpoints = spec["scenario"], spec["checkpoints"]

    ok_a, v_a = _full_run("module", scenario, checkpoints)
    ok_b, v_b = _full_run("module", scenario, checkpoints)
    assert ok_a and ok_b, f"{v_a} / {v_b}"

    cont_a = sorted(_run_op("module", "continuous", scenario=scenario)["schedule"], key=lambda r: r["id"])
    cont_b = sorted(_run_op("module", "continuous", scenario=scenario)["schedule"], key=lambda r: r["id"])
    assert cont_a == cont_b, "repeated continuous runs on identical input produced different schedules"


def test_output_numeric_validity():
    import math
    name, spec = INSTANCES[0]
    result = _run_op("module", "continuous", scenario=spec["scenario"])
    for rec in result["schedule"]:
        for key in ("start_time", "completion_time", "server"):
            v = rec[key]
            assert isinstance(v, (int, float))
            assert not (isinstance(v, float) and (math.isnan(v) or math.isinf(v)))
