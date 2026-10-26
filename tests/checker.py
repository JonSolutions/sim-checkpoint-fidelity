"""
Independent checking logic for the repaired simqueue package. Three
kinds of checks, each recomputed from raw evidence -- never from a
self-reported summary field the repaired package produced:

  * check_schedule_validity: structural sanity on a single schedule
    (every job scheduled exactly once, no server double-booked, every
    completion_time consistent with its own start_time + service_time,
    every number finite).
  * check_against_independent: the repaired package's *continuous*-mode
    result must match independent_sim.py's ground truth exactly -- this
    is a genuinely separate implementation (see independent_sim.py's
    own docstring), so it catches a wrong base scheduling rule (bad
    aging formula, bad tie-break, ignoring priority) independent of
    whether checkpointing is involved at all.
  * check_fidelity: the repaired package's own checkpoint(+chained
    checkpoint)+resume result, on the very same scenario, must match
    the repaired package's own continuous-mode result exactly. This
    targets the checkpoint/resume state-handling defects specifically,
    independent of whether the base scheduling rule itself is right
    (check_against_independent already covers that).
"""
import math


def _finite(x):
    return isinstance(x, (int, float)) and not (isinstance(x, float) and (math.isnan(x) or math.isinf(x)))


def check_schedule_validity(scenario, schedule):
    violations = []
    job_ids = {j["id"] for j in scenario["jobs"]}
    job_service_time = {j["id"]: j["service_time"] for j in scenario["jobs"]}
    seen = set()

    for rec in schedule:
        for key in ("start_time", "completion_time", "server"):
            if key not in rec or not _finite(rec[key]):
                violations.append(f"record for job {rec.get('id')} has non-finite or missing {key}")
        if "id" not in rec:
            violations.append("a schedule record is missing 'id'")
            continue
        jid = rec["id"]
        if jid not in job_ids:
            violations.append(f"schedule contains unknown job id {jid}")
            continue
        if jid in seen:
            violations.append(f"job {jid} appears more than once in the schedule")
        seen.add(jid)
        expected_dur = job_service_time[jid]
        actual_dur = rec.get("completion_time", 0) - rec.get("start_time", 0)
        if abs(actual_dur - expected_dur) > 1e-6:
            violations.append(
                f"job {jid}: completion_time - start_time = {actual_dur}, "
                f"expected exactly its service_time {expected_dur}"
            )

    missing = job_ids - seen
    if missing:
        violations.append(f"jobs never scheduled: {sorted(missing)}")

    # no server double-booked: no two records on the same server may overlap in time
    by_server = {}
    for rec in schedule:
        by_server.setdefault(rec.get("server"), []).append(rec)
    for sid, recs in by_server.items():
        recs = sorted(recs, key=lambda r: r["start_time"])
        for a, b in zip(recs, recs[1:]):
            if b["start_time"] < a["completion_time"] - 1e-9:
                violations.append(
                    f"server {sid} runs job {a['id']} until {a['completion_time']} "
                    f"but job {b['id']} starts at {b['start_time']} on the same server"
                )

    return (len(violations) == 0, violations)


def _normalize(schedule):
    return sorted(
        [{"id": r["id"], "start_time": round(r["start_time"], 6),
          "server": r["server"], "completion_time": round(r["completion_time"], 6)}
         for r in schedule],
        key=lambda r: r["id"],
    )


def check_against_independent(scenario, repaired_schedule, independent_schedule):
    a = _normalize(repaired_schedule)
    b = _normalize(independent_schedule)
    if a == b:
        return True, []
    return False, [
        "repaired package's continuous-mode result does not match the independently "
        "computed ground truth for this scenario",
        f"repaired: {a}",
        f"independent: {b}",
    ]


def check_fidelity(checkpointed_schedule, continuous_schedule):
    a = _normalize(checkpointed_schedule)
    b = _normalize(continuous_schedule)
    if a == b:
        return True, []
    return False, [
        "checkpoint(+resume) result does not match the same package's own continuous-mode "
        "result for the identical scenario",
        f"checkpointed: {a}",
        f"continuous: {b}",
    ]
