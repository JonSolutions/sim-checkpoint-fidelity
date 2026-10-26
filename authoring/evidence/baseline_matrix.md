# Baseline / ablation matrix

All four rows below were produced by actually running the real
`tests/test.sh` entrypoint (privilege-dropped subprocess execution,
the full pytest suite, the real reward file) against four different
states of `/app/simqueue/engine.py` -- not by calling the checker
functions in-process. The two "fix ... only" variants are checked into
this evidence folder as `_variant_fix_defect1_only.py` and
`_variant_fix_defect2_only.py` for reproducibility; they are not part
of the shipped bundle proper (nothing in `authoring/` is ever mounted
into any container).

| Variant | Result | Failing tests |
|---|---|---|
| Buggy engine (shipped) | 9/15 pass, reward 0 | `aging-cross-1`, `single-server-many-classes`, `boundary-tie-1`, `boundary-tie-2`, `boundary-tie-chained`, `test_cli_interface_matches_module_interface` |
| Fix defect 1 only (raw ingredients exported instead of a precomputed priority; boundary routine left buggy) | 11/15 pass, reward 0 | `boundary-tie-1`, `boundary-tie-2`, `boundary-tie-chained`, `test_cli_interface_matches_module_interface` |
| Fix defect 2 only (boundary routine unified into the main loop; stale-priority export left buggy) | 13/15 pass, reward 0 | `aging-cross-1`, `single-server-many-classes` |
| Fix both (reference) | 15/15 pass, reward 1 | none (3 consecutive clean runs) |

This directly confirms the two defects are independent (fixing either
one alone leaves a distinct, non-overlapping set of failures) and that
the hidden suite actually discriminates each of them separately, not
just in combination.

## Why the three `boundary-tie-*` scenarios exist as hand-crafted cases

The other nine scenarios were designed for breadth (server count, job
mix, checkpoint placement, a job arriving at the exact checkpoint
instant, a two-hop chain) rather than to deliberately land on a
simultaneous multi-server completion, and none of them do by accident:
running the fix-defect-1-only variant (which still has the buggy
boundary-reconstruction routine) against just those nine confirms all
nine pass -- 9/9, zero failures -- so the boundary defect genuinely
needs a scenario built to trigger it, not just enough scenarios and
enough luck. `boundary-tie-1`, `boundary-tie-2`, and
`boundary-tie-chained` were built by deliberately setting two or three
jobs' arrival and service times so their completions land on the exact
same instant, then choosing the checkpoint time to be exactly that
instant. That this genuinely isolates the second defect is exactly
what the ablation table above shows: fixing defect 1 alone still fails
all three of them, and fixing defect 2 alone (leaving defect 1 broken)
passes all three of them.

## Independent-implementation fuzz test

`tests/independent_sim.py`'s continuous-mode output was compared
against `solution/reference_engine.py`'s continuous-mode output over
200 randomly generated scenarios (1-4 servers, 1-3 classes with random
base priorities in [-10, 10] and aging rates in [0, 3], 1-12 jobs with
random arrival gaps up to 3.0 and service times up to 5.0, seeded with
Python's `random.seed(42)` for this authoring check only -- this seed
has no bearing on anything shipped or graded). Zero mismatches across
all 200 trials.
