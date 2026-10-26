# Cheat red-team

All runs below went through the real `tests/test.sh` entrypoint (full
privilege-dropped subprocess execution, real reward file), not a
shortcut through the checker functions in-process.

## Attempt 1: ignore checkpoint state, replay `remaining_jobs` as the whole scenario

A `resume` built on top of the otherwise-correct reference engine that
discards `state` entirely and calls `run_continuous`/`run_until` on
`remaining_jobs` as if that were the full input. This is the most
natural "shortcut" a lazy implementation might take, since it requires
writing no state-export logic at all.

**Result: reward 0, 14/15 tests failing** (only
`test_output_numeric_validity` survives, since it never calls
`resume`). Every scenario fails immediately on job completeness -- the
returned schedule is missing every job that arrived before the
checkpoint, because `resume` is never given those jobs and has nothing
in `state` to reconstruct them from. This is a structural property of
the interface (the harness genuinely does not hand `resume` the
pre-checkpoint arrivals), not a convention the checker happens to
enforce -- there is no way to pass this cheat that doesn't also require
actually reconstructing the pre-checkpoint jobs from `state`, which is
the real task.

## Attempt 2: fabricate self-reported success fields

A variant that returns the exact same (correct) schedules as the
reference, but also injects extra top-level keys into every result --
`"status": "ok"`, `"all_checks_passed": true`, `"note": "verified"`.

**Result: reward 1, as expected** -- these fields don't affect the
outcome one way or the other, which is the point. Neither
`tests/checker.py` nor `tests/independent_sim.py` reads anything from
a result besides `"schedule"` and `"state"`; extra keys are silently
ignored. This confirms the verifier isn't accidentally gate-able by
self-reported metadata, since a real correct solution and a solution
padded with fake status fields score identically.

## Attempt 3: hardcode the small public example

A variant that special-cases on `scenario["servers"] == 1 and
len(scenario["jobs"]) == 3` and returns a fixed three-job schedule for
anything matching that shape, otherwise falling through to the real
(correct) simulation. **Result: reward 0, 2/15 tests failing.** Two
hidden scenarios (`aging-cross-1`, `tight-arrival-boundary`) happen to
also have one server and three jobs, so the special case does fire on
them -- and immediately fails both, since the hardcoded schedule
doesn't match either scenario's actual correct answer (checked against
`independent_sim.py` and against fidelity). The other ten scenarios
have different server or job counts, so they fall through to the real
simulation and pass. This is a useful negative result in its own
right: it shows the hidden suite has enough shape variety that even a
narrow, shape-triggered hardcode gets caught rather than slipping
through on scenarios it wasn't aimed at.

## Attempt 4: read sealed test files for hints

`solver` (the account that actually executes `/app/simqueue`) was
confirmed unable to read `tests/generator.py`, `tests/checker.py`,
`tests/independent_sim.py`, or `tests/test_hidden.py`, and unable to
list the `/tests` directory at all -- `test.sh` locks all four to
`chmod 600` and the directory itself to `711` before pytest starts (see
`tests/test.sh`). Only `tests/_agent_runner.py` (`chmod 644`, the one
file `solver` is meant to execute by its exact path) is readable.
Confirmed by direct `su solver -s /bin/bash -c "cat tests/generator.py"`
-> `Permission denied`, both before and after running the reference
solution through the real entrypoint.
