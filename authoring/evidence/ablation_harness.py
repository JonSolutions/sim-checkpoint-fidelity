import sys
sys.path.insert(0, "tests")
sys.path.insert(0, "solution")
sys.path.insert(0, "authoring/evidence")
import generator
import independent_sim
import checker


def run_case(engine_mod, name, spec):
    scenario = spec["scenario"]
    checkpoints = spec["checkpoints"]

    cont = engine_mod.run_continuous(scenario)["schedule"]
    ind = independent_sim.run_continuous_independent(scenario)["schedule"]
    ok1, v1 = checker.check_schedule_validity(scenario, cont)
    ok2, v2 = checker.check_against_independent(scenario, cont, ind)

    state = None
    accum = []
    prev_t = None
    for t in checkpoints:
        if state is None:
            out = engine_mod.run_until(scenario, t)
        else:
            remaining = [j for j in scenario["jobs"] if j["arrival_time"] >= prev_t]
            out = engine_mod.resume(state, remaining, until=t)
        accum += out["schedule"]
        state = out["state"]
        prev_t = t
    remaining = [j for j in scenario["jobs"] if j["arrival_time"] >= prev_t]
    final = engine_mod.resume(state, remaining, until=None)
    accum += final["schedule"]

    ok3, v3 = checker.check_schedule_validity(scenario, accum)
    ok4, v4 = checker.check_fidelity(accum, cont)

    ok = ok1 and ok2 and ok3 and ok4
    return ok, v1 + v2 + v3 + v4


def run_all(engine_mod):
    results = {}
    for name, spec in generator.hidden_instances():
        ok, violations = run_case(engine_mod, name, spec)
        results[name] = (ok, violations)
    return results


def summarize(label, results):
    npass = sum(1 for ok, _ in results.values() if ok)
    ntotal = len(results)
    print(f"{label}: {npass}/{ntotal} pass")
    for name, (ok, violations) in results.items():
        mark = "ok  " if ok else "FAIL"
        print(f"    {mark} {name}" + ("" if ok else f"  -- {violations[0]}"))


if __name__ == "__main__":
    import importlib

    import reference_engine
    summarize("REFERENCE (both fixed)", run_all(reference_engine))

    sys.modules.pop("engine", None)
    import _variant_fix_defect1_only as fix1
    summarize("FIX DEFECT 1 ONLY (defect2 still present)", run_all(fix1))

    import _variant_fix_defect2_only as fix2
    summarize("FIX DEFECT 2 ONLY (defect1 still present)", run_all(fix2))

    sys.path.insert(0, "environment/app")
    import simqueue.engine as buggy
    summarize("BUGGY (shipped, both present)", run_all(buggy))
