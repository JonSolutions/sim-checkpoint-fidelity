# Design gate (originality self-check)

## 1. Closest textbook/named problem families

- **Discrete-event simulation (DES) with an event-priority queue.** The
  general shape -- servers, arrivals, completions, a priority rule --
  is standard DES material (any SimPy-style tutorial covers it). But
  the required *output* here is never "implement DES" or "implement
  aging priority"; those are the easy, correctly-shipped half of the
  package. What's graded is exclusively whether checkpointing and
  resuming reproduces the same trajectory as an uninterrupted run --
  there is no DES textbook chapter titled "checkpoint fidelity," and
  the instruction never names or implies any particular
  serialization/reconstruction technique.
- **Priority scheduling with aging (starvation avoidance).** Aging to
  prevent starvation is a known OS-scheduling idea. The formula is
  disclosed outright in `instruction.md` -- there is nothing to recall
  here, and getting the formula right is necessary but nowhere near
  sufficient: the shipped package already implements the formula
  correctly for a plain continuous run, and a solver who only fixes
  the checkpoint-time staleness in how that formula gets applied still
  fails 4 of 15 tests on the boundary-reconstruction defect alone (see
  `baseline_matrix.md`).
- **Snapshot/checkpoint-restart in distributed systems.** The
  closest real-world analogy (process checkpointing, VM live
  migration, Spark/Flink state snapshots) is a systems-engineering
  practice, not a citable algorithm with a name and a paper. There is
  no "the X algorithm for checkpoint fidelity" to pattern-match to.

## 2. Swap test against prior work

This is the second task I've built for this program. The first
(`arq-multiplex-repair`, since abandoned after failing quality review
twice for being, at its core, a networking bug-fix task wearing
applied-mathematics metadata) graded a completely different kind of
correctness: wire-level ARQ delivery semantics and a max-min fair
resource-allocation certificate, checked via replaying a
loss/duplication-modeled event log against a fairness oracle. This
task's crux is checkpoint/resume state-reconstruction fidelity in a
deterministic scheduler, checked by diffing two runs of the same
package against each other and against an independently structured
ground truth. No shared code, no shared verification strategy, no
shared failure mode: a solution to one task does not transfer to the
other by renaming nouns and swapping a cost function. Nothing else in
my back-catalogue exists to swap-test against.

## 3. Is there a citable literature name for the exact fix needed here?

No. "Store raw ingredients instead of a precomputed derived value
across a serialization boundary" and "don't let two implementations of
the same event-processing logic drift apart" are general software
engineering hygiene, not named algorithms. Searching for either defect
by name turns up nothing to recall -- the only way to find them is to
build a differential harness (continuous vs. checkpoint+resume) and
observe where it disagrees, which is exactly what the reference
solution's own development process did (see `baseline_matrix.md`).
