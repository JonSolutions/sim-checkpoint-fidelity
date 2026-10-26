# sim-checkpoint-fidelity

## Difficulty

`/app/simqueue` simulates a small pool of identical servers pulling
jobs off a shared queue under a priority-with-aging rule, and supports
checkpointing a run partway through so it can be resumed later. The
package runs to completion on every input and returns a
plausible-looking schedule -- it never crashes, and there is no error
status to notice.

The base scheduling rule itself (priority with aging, non-preemptive,
deterministic tie-breaks) is genuinely simple, and the shipped package
gets it right in a single continuous run. The actual difficulty is
entirely in what happens across a checkpoint boundary, from two
independent defects, neither of which is a named algorithm gone
wrong -- both are state-handling bugs that only show up by constructing
the right scenario and diffing two runs against each other.

**Defect 1 (broad).** The exported checkpoint state folds each waiting
job's effective priority into a single number computed at the moment
of the checkpoint, instead of carrying the raw arrival time and class
forward. A resumed run keeps ranking pre-checkpoint jobs by that frozen
number even as simulated time keeps advancing, while jobs that arrive
*after* the checkpoint are still correctly ranked against the live
clock -- so the two groups end up compared on different footings. This
only produces a visibly wrong schedule when a checkpoint lands with
enough of a time gap before the next real scheduling decision that two
waiting jobs' relative priority would genuinely have flipped by aging
in between; most checkpoint placements don't happen to create that
gap, which is exactly why this doesn't show up everywhere.

**Defect 2 (narrow).** Independently, `resume` has a separate
routine dedicated to servers that finish exactly on the checkpoint
instant -- and that routine reconstructs which server frees up in which
order differently than the ordinary event loop does everywhere else in
the codebase. It's invisible unless a checkpoint happens to land
exactly when two or more servers complete simultaneously with jobs
still waiting to be assigned. Landing a checkpoint exactly on that
condition takes deliberate construction, not luck -- see
`authoring/evidence/baseline_matrix.md` for how that was confirmed
empirically.

A statistical shortcut is also closed off structurally rather than by
convention: `resume` is never given the jobs that arrived before its
own checkpoint instant, only the ones arriving at or after it, so a
"just re-run everything from scratch and ignore whatever state you were
handed" shortcut can't even see the jobs it would need to fabricate a
plausible-looking answer -- it fails immediately on job completeness,
not on some subtler downstream check.

This is the kind of work a backend or simulation engineer does
whenever a system needs to support pausing and resuming (or migrating,
or forking alternate continuations from a saved point) without
silently changing behavior: building a differential check between the
interrupted and uninterrupted paths and using it to localize exactly
where re-entry state diverges from live state. Data is fully synthetic
and fully deterministic -- there is no randomness anywhere in this
task's domain, so nothing here is graded on a tolerance; every check is
an exact match.

## Reference solution

`solution/reference_engine.py` makes two independent corrections.
Checkpoint export now carries only raw ingredients for each waiting
job (`arrival_time`, `class`, `service_time`), never a precomputed
priority, so every priority computation anywhere in the codebase --
during a continuous run or immediately after a resume -- goes through
the same formula against the current simulation clock. Second, the
separate "catch up on servers that finished exactly at the checkpoint
instant" routine is removed entirely: `resume` just reconstructs
busy/idle servers directly from state and then hands off to the exact
same event-processing loop used everywhere else in the engine. That
unification is what makes the checkpoint boundary correct by
construction rather than by patching the specific reordering symptom
-- there's no special case left to get subtly wrong a second time.

The reference does not claim these are the only two ways a
checkpoint/resume implementation could go wrong, only that this fix
satisfies the disclosed contract -- including chained checkpoints and
simultaneous-completion boundaries -- on every scenario tested against
it, and was fuzz-tested against an independently structured second
implementation over 200 randomized scenarios with zero mismatches (see
Verification below).

## Verification

The verifier runs in a separate, network-isolated container and never
imports or executes the repaired package in the same process that
writes the reward file: every invocation happens in a subprocess that
has dropped privileges to an unprivileged `solver` account (uid 10001)
before touching `/app/simqueue`.

**Correctness against an independent implementation**
(`tests/independent_sim.py`) recomputes the continuous-mode ground
truth using a structurally different mechanism -- a `heapq`-based event
queue that pushes a completion event only once a job is actually
assigned, rather than the reference's repeated linear scan over
currently-busy servers and the next pending arrival. This module was
fuzz-tested against the reference over 200 randomized scenarios (varied
server counts, class counts, aging rates, and job mixes) with zero
mismatches. The repaired package's own `run_continuous` output must
match this independent computation exactly, which catches a wrong base
scheduling rule (bad aging formula, bad tie-break, ignoring priority
entirely) independent of whether checkpointing is involved at all.

**Checkpoint/resume fidelity** (`tests/checker.py`) requires the
repaired package's own checkpoint(-plus-chained-resume) output, on a
given scenario, to match that same package's own continuous-mode
output on the identical scenario, exactly. This targets the two
checkpoint-state defects specifically, independent of whether the base
scheduling rule is right (the independent-implementation check above
already covers that).

**Structural validity** (also `tests/checker.py`) is recomputed
directly from the returned schedule, never trusted from any
self-reported field: every job scheduled exactly once, no server ever
double-booked (no two records on the same server overlap in time), and
every `completion_time` equals its own `start_time` plus that job's
`service_time`.

**Hidden scenarios.** All twelve are hand-specified, fixed payloads --
there is no procedural generator and no randomness anywhere in this
task's domain, so there is no seed to disclose and no tolerance
anywhere in this task's grading. Nine (`small-1` through
`long-horizon-1`) give broad coverage across server counts, job mixes,
and checkpoint placement, including a job that arrives at the exact
instant of a checkpoint (`tight-arrival-boundary`, to pin down the "at
or after" convention for which jobs `resume` is handed) and a two-hop
checkpoint chain (`chained-cross`). Three (`boundary-tie-1`,
`boundary-tie-2`, `boundary-tie-chained`) are specifically engineered
to land a checkpoint exactly on a simultaneous multi-server completion
with jobs still waiting, because an earlier attempt at varying the
first nine's checkpoint timing more loosely was measured, empirically,
not to land on that condition reliably.

**Ablation, measured through the real `tests/test.sh` entrypoint** (not
just by calling the checkers in-process):

| Variant | Result |
|---|---|
| Buggy engine (shipped, both defects present) | 9/15 pass, reward 0 -- fails `aging-cross-1`, `single-server-many-classes`, all 3 `boundary-tie-*`, and the CLI test |
| Fix defect 1 only (stale-priority export) | 11/15 pass, reward 0 -- fails exactly the 3 `boundary-tie-*` scenarios plus the CLI test (which reuses `boundary-tie-1`) |
| Fix defect 2 only (boundary reconstruction) | 13/15 pass, reward 0 -- fails exactly `aging-cross-1` and `single-server-many-classes` |
| Fix both (reference) | 15/15 pass, reward 1 (3 consecutive clean runs) |

(The 15 counts are the 12 parametrized scenario tests plus the
CLI-vs-module, determinism, and finite-number tests. All four numbers
above came from actually running `tests/test.sh` against each variant,
not from calling the checker functions in-process.)

A structural cheat was also run through the real `tests/test.sh`
entrypoint: a `resume` built on top of the correct base scheduling
logic that simply ignores the `state` it's handed and treats
`remaining_jobs` as though it were the entire scenario. Reward 0, 14 of
15 tests failing (only the continuous-only numeric-validity check
survives, since it never calls `resume` at all) -- it can't fabricate a
schedule for jobs it was never given, since `resume` never receives the
jobs that arrived before its own checkpoint instant, so it fails
immediately on job completeness rather than on some subtler downstream
check. See `authoring/evidence/cheat_redteam.md`.

Both the module interface (`simqueue.engine`'s three functions) and the
CLI (`python -m simqueue.cli`) are exercised, along with a determinism
check (identical input run twice must give an identical schedule) and a
finite-JSON-number check. The verifier does not use the reference
solution's own output as ground truth for any instance.
