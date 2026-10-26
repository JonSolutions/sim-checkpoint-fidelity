"""
Hidden scenarios for sim-checkpoint-fidelity.

Every scenario is a fully hand-specified, fixed payload -- nothing here
is procedurally randomized. There is no randomness anywhere in the
domain itself (arrival times, service times, and the priority formula
are all deterministic given the input), so there is no seed to disclose
and no statistical tolerance anywhere in this task's grading: every
check is an exact match.

Nine scenarios ("small-1" through "no-aging-plain") give broad coverage
across server counts, job mixes, and checkpoint placement, and mostly
exercise the aging-staleness defect whenever a scenario's checkpoint
lands before a meaningful time gap to the next real scheduling
decision. Three ("boundary-tie-*") are specifically engineered because
an earlier attempt at varying the first nine's checkpoint placement
more loosely was checked, empirically, not to reliably land a
checkpoint exactly on a simultaneous multi-server completion -- that
takes deliberate construction, not luck -- and that is the only
situation that exercises the second, narrower defect.

Each scenario carries a "checkpoints" list: the times at which the
harness checkpoints the run (via run_until the first time, resume(...,
until=...) for every hop after that), in strictly increasing order,
before a final resume(..., until=None) runs it to completion.
"""

CLASSES_BASIC = {
    "gold": {"base_priority": 0.0, "aging_rate": 0.0},
    "silver": {"base_priority": 10.0, "aging_rate": 0.0},
    "bronze": {"base_priority": 20.0, "aging_rate": 0.0},
}


def _scn(servers, classes, jobs):
    return {"servers": servers, "classes": classes, "jobs": jobs}


HIDDEN_SUITE = [
    ("small-1", {
        "scenario": _scn(1, CLASSES_BASIC, [
            {"id": "j0", "arrival_time": 0.0, "class": "gold", "service_time": 3.0},
            {"id": "j1", "arrival_time": 0.5, "class": "silver", "service_time": 2.0},
            {"id": "j2", "arrival_time": 4.0, "class": "bronze", "service_time": 1.0},
        ]),
        "checkpoints": [1.5],
    }),

    ("aging-cross-1", {
        "scenario": _scn(1, {
            "occupant": {"base_priority": -100.0, "aging_rate": 0.0},
            "slowclass": {"base_priority": 10.0, "aging_rate": 0.1},
            "fastclass": {"base_priority": 10.0, "aging_rate": 1.0},
        }, [
            {"id": "j0", "arrival_time": 0.0, "class": "occupant", "service_time": 10.0},
            {"id": "j1", "arrival_time": 1.0, "class": "slowclass", "service_time": 1.0},
            {"id": "j2", "arrival_time": 2.4, "class": "fastclass", "service_time": 1.0},
        ]),
        "checkpoints": [2.5],
    }),

    ("aging-cross-2", {
        "scenario": _scn(2, {
            "occupant": {"base_priority": -100.0, "aging_rate": 0.0},
            "a": {"base_priority": 5.0, "aging_rate": 0.2},
            "b": {"base_priority": 5.0, "aging_rate": 0.6},
            "c": {"base_priority": 5.0, "aging_rate": 1.5},
        }, [
            {"id": "occ0", "arrival_time": 0.0, "class": "occupant", "service_time": 12.0},
            {"id": "occ1", "arrival_time": 0.0, "class": "occupant", "service_time": 12.0},
            {"id": "j0", "arrival_time": 1.0, "class": "a", "service_time": 2.0},
            {"id": "j1", "arrival_time": 1.5, "class": "b", "service_time": 2.0},
            {"id": "j2", "arrival_time": 2.0, "class": "c", "service_time": 2.0},
        ]),
        "checkpoints": [3.0],
    }),

    ("chained-cross", {
        "scenario": _scn(1, {
            "occupant": {"base_priority": -100.0, "aging_rate": 0.0},
            "slow": {"base_priority": 8.0, "aging_rate": 0.05},
            "fast": {"base_priority": 8.0, "aging_rate": 0.8},
        }, [
            {"id": "j0", "arrival_time": 0.0, "class": "occupant", "service_time": 20.0},
            {"id": "j1", "arrival_time": 1.0, "class": "slow", "service_time": 1.0},
            {"id": "j2", "arrival_time": 3.0, "class": "fast", "service_time": 1.0},
            {"id": "j3", "arrival_time": 5.0, "class": "fast", "service_time": 1.0},
        ]),
        "checkpoints": [2.0, 6.0],
    }),

    ("wide-1", {
        "scenario": _scn(4, {
            "a": {"base_priority": 0.0, "aging_rate": 0.3},
            "b": {"base_priority": 5.0, "aging_rate": 0.1},
            "c": {"base_priority": 10.0, "aging_rate": 0.5},
        }, [
            {"id": f"j{i}", "arrival_time": round(i * 0.7, 2), "class": ["a", "b", "c"][i % 3],
             "service_time": 1.5 + (i % 4) * 0.5}
            for i in range(14)
        ]),
        "checkpoints": [4.2],
    }),

    ("tight-arrival-boundary", {
        "scenario": _scn(1, CLASSES_BASIC, [
            {"id": "j0", "arrival_time": 0.0, "class": "gold", "service_time": 3.0},
            {"id": "j1", "arrival_time": 3.0, "class": "silver", "service_time": 2.0},
            {"id": "j2", "arrival_time": 3.0, "class": "gold", "service_time": 1.0},
        ]),
        "checkpoints": [3.0],
    }),

    ("single-server-many-classes", {
        "scenario": _scn(1, {
            "occupant": {"base_priority": -100.0, "aging_rate": 0.0},
            "x": {"base_priority": 6.0, "aging_rate": 0.4},
            "y": {"base_priority": 6.0, "aging_rate": 0.1},
            "z": {"base_priority": 3.0, "aging_rate": 0.0},
        }, [
            {"id": "j0", "arrival_time": 0.0, "class": "occupant", "service_time": 15.0},
            {"id": "j1", "arrival_time": 1.0, "class": "x", "service_time": 1.0},
            {"id": "j2", "arrival_time": 2.0, "class": "y", "service_time": 1.0},
            {"id": "j3", "arrival_time": 4.0, "class": "z", "service_time": 1.0},
        ]),
        "checkpoints": [3.0, 9.0],
    }),

    ("no-aging-plain", {
        "scenario": _scn(2, CLASSES_BASIC, [
            {"id": "j0", "arrival_time": 0.0, "class": "gold", "service_time": 2.0},
            {"id": "j1", "arrival_time": 0.0, "class": "silver", "service_time": 2.0},
            {"id": "j2", "arrival_time": 0.5, "class": "bronze", "service_time": 1.0},
            {"id": "j3", "arrival_time": 1.5, "class": "gold", "service_time": 1.0},
        ]),
        "checkpoints": [1.0],
    }),

    ("long-horizon-1", {
        "scenario": _scn(2, {
            "occupant": {"base_priority": -100.0, "aging_rate": 0.0},
            "p": {"base_priority": 4.0, "aging_rate": 0.2},
            "q": {"base_priority": 4.0, "aging_rate": 0.35},
        }, [
            {"id": "occ0", "arrival_time": 0.0, "class": "occupant", "service_time": 25.0},
            {"id": "j0", "arrival_time": 2.0, "class": "p", "service_time": 3.0},
            {"id": "j1", "arrival_time": 4.0, "class": "q", "service_time": 3.0},
            {"id": "j2", "arrival_time": 6.0, "class": "p", "service_time": 3.0},
        ]),
        "checkpoints": [20.0],
    }),

    # -- specifically engineered: simultaneous multi-server completion
    # landing exactly on the checkpoint boundary --
    ("boundary-tie-1", {
        "scenario": _scn(2, CLASSES_BASIC, [
            {"id": "j0", "arrival_time": 0.0, "class": "gold", "service_time": 4.0},
            {"id": "j1", "arrival_time": 0.0, "class": "gold", "service_time": 4.0},
            {"id": "j2", "arrival_time": 1.0, "class": "gold", "service_time": 1.0},
            {"id": "j3", "arrival_time": 1.0, "class": "silver", "service_time": 1.0},
        ]),
        "checkpoints": [4.0],
    }),

    ("boundary-tie-2", {
        "scenario": _scn(3, {
            "gold": {"base_priority": 0.0, "aging_rate": 0.0},
            "silver": {"base_priority": 10.0, "aging_rate": 0.0},
            "bronze": {"base_priority": 20.0, "aging_rate": 0.0},
        }, [
            {"id": "j0", "arrival_time": 0.0, "class": "gold", "service_time": 5.0},
            {"id": "j1", "arrival_time": 0.0, "class": "silver", "service_time": 5.0},
            {"id": "j2", "arrival_time": 0.0, "class": "bronze", "service_time": 5.0},
            {"id": "j3", "arrival_time": 1.0, "class": "bronze", "service_time": 1.0},
            {"id": "j4", "arrival_time": 1.0, "class": "silver", "service_time": 1.0},
            {"id": "j5", "arrival_time": 1.0, "class": "gold", "service_time": 1.0},
        ]),
        "checkpoints": [5.0],
    }),

    ("boundary-tie-chained", {
        "scenario": _scn(2, CLASSES_BASIC, [
            {"id": "j0", "arrival_time": 0.0, "class": "gold", "service_time": 3.0},
            {"id": "j1", "arrival_time": 0.0, "class": "silver", "service_time": 3.0},
            {"id": "j2", "arrival_time": 0.5, "class": "bronze", "service_time": 2.0},
            {"id": "j3", "arrival_time": 3.0, "class": "gold", "service_time": 4.0},
            {"id": "j4", "arrival_time": 3.0, "class": "silver", "service_time": 4.0},
            {"id": "j5", "arrival_time": 3.5, "class": "gold", "service_time": 1.0},
            {"id": "j6", "arrival_time": 3.5, "class": "silver", "service_time": 1.0},
        ]),
        "checkpoints": [1.0, 7.0],
    }),
]


def hidden_instances():
    for name, spec in HIDDEN_SUITE:
        yield name, spec
