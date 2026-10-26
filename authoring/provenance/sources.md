# Data provenance

Every scenario in this task -- the twelve hidden ones in
`tests/generator.py`, and the worked example in `instruction.md` -- is
a hand-specified, fixed payload written directly for this task. None
of it comes from a real production system, a real trace, or a real
capture of any kind, and there is no procedural random generator
anywhere in `tests/generator.py`.

There is no randomness anywhere in this task's domain at all: arrival
times, service times, class parameters, and checkpoint times are all
fixed numbers chosen by hand to exercise specific behavior (breadth of
server/job-count coverage, an aging crossing within a bounded time
window, a simultaneous multi-server completion landing exactly on a
checkpoint instant). There is accordingly no seed to disclose anywhere
in this task, unlike a task whose domain has genuine stochastic
elements.

The one place a seed appears anywhere in this bundle is
`authoring/evidence/baseline_matrix.md`'s fuzz test, which used
Python's `random.seed(42)` purely as an authoring-time check (comparing
`solution/reference_engine.py` against `tests/independent_sim.py` over
200 randomly generated scenarios to build confidence that the two
implementations agree in general, not just on the twelve hand-picked
scenarios). That seed has no bearing on anything shipped or graded --
it never appears in `environment/`, `tests/generator.py`, or any
graded scenario.

Generative assistance: the environment/solution/tests code scaffolding
was written with AI assistance (Claude), as permitted by the project's
own guidance for tooling and test-data generation; `instruction.md`'s
prose was authored directly by the task author, not generated and then
lightly edited.
