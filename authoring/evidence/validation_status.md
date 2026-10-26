# Validation status

No Docker daemon was available in the authoring environment
(`docker build` fails with "failed to connect to the docker API at
unix:///var/run/docker.sock ... no such file or directory"), so the
real `harbor run -a oracle`, `harbor run -a nop`, and `harbor check`
commands were never executed. Everything below was instead validated
with the manual mirror-and-privilege-drop reproduction described in
the project's own master guide: `environment/app/simqueue` and
`tests/` copied into world-readable locations at `/app` and `/tests`,
the real pre-existing `solver` (uid 10001) system account used, and
the actual `bash tests/test.sh` entrypoint invoked directly (not
`pytest` called by hand) -- so a bug in the reward/permission logic
itself would show up, not just a bug in the test assertions.

## What was actually run, and the result

- **Buggy engine (shipped)** through `tests/test.sh`: reward `0`,
  9/15 tests passing. Failures: `aging-cross-1`,
  `single-server-many-classes`, `boundary-tie-1`, `boundary-tie-2`,
  `boundary-tie-chained`, `test_cli_interface_matches_module_interface`.
- **Reference solution** (`solution/solve.sh` applied, i.e. the oracle
  run) through `tests/test.sh`: reward `1`, 15/15 tests passing,
  repeated 3 consecutive times with identical results (see
  `test_hidden.py::test_determinism` for the in-suite determinism
  check on top of this).
- **Fix-defect-1-only variant** through `tests/test.sh`: reward `0`,
  11/15 passing, failing exactly the 3 `boundary-tie-*` scenarios plus
  the CLI test.
- **Fix-defect-2-only variant** through `tests/test.sh`: reward `0`,
  13/15 passing, failing exactly `aging-cross-1` and
  `single-server-many-classes`.
- **Isolation**: `su solver -s /bin/bash -c "cat /tests/generator.py"`
  (and the same for `checker.py`, `independent_sim.py`,
  `test_hidden.py`) all returned `Permission denied`; `ls /tests` as
  `solver` returned `Permission denied` (directory listing blocked);
  `head -1 /tests/_agent_runner.py` as `solver` succeeded, confirming
  the one file `solver` needs is reachable while the sealed suite is
  not. Checked both before and after running the reference solution.
- **Cheat red-team** (four attempts: ignore-checkpoint-state,
  fake-status-fields, hardcode-small-shape, read-sealed-files) all run
  through the real entrypoint -- see `cheat_redteam.md` for the exact
  commands and results (three score 0 as intended, one -- the harmless
  fake-status-fields variant -- correctly scores 1 since it's built on
  otherwise-correct logic).
- **Independent-implementation fuzz test**: `reference_engine.py`'s
  and `independent_sim.py`'s continuous-mode outputs compared over 200
  randomly generated scenarios, zero mismatches (see
  `baseline_matrix.md`).
- **`task.toml` parses** via `tomllib.load`; `[task].keywords` mirrors
  `[metadata].tags` exactly; `[task].authors` mirrors
  `metadata.author_name`/`author_email` exactly; `artifacts =
  ["/app/simqueue"]` is present and non-empty.
- **`instruction.md`'s closing sentence** verified byte-exact via
  `tail -c 200 instruction.md` and a direct Python `repr()` of the
  file's trailing bytes: ends with exactly one blank line, the
  required sentence with `N = 14400` substituted, and exactly one
  trailing newline.
- **Bundle-wide grep** for leaked defect markers (`defect`, `bug`,
  `fixme`, `broken`, case-insensitive) across `environment/`,
  `solution/`, and `instruction.md`: no hits. Grep for any leftover
  reference to this project's prior, abandoned task
  (`arqmux`, `water-filling`, `fairness_oracle`, `max-min`) anywhere in
  the bundle: no hits.

## What was NOT run, and remains unverified outside the real Harbor pipeline

- The actual `harbor run -a oracle -e docker` / `-a nop` / `harbor
  check` commands themselves (no Docker daemon available here).
- The AI-authorship screen on `instruction.md`.
- Similarity against the public task set, other submissions, or this
  account's own back-catalogue beyond the swap-test reasoning in
  `design_gate.md`.
- The easiness prefilter (3 lighter-model trials) and the difficulty
  probe (8 frontier-agent attempts) -- both require the live grading
  infrastructure and access to the actual agent models used there,
  neither of which this authoring environment has. The difficulty
  reasoning in `task.toml`'s `difficulty_explanation` and this
  bundle's `README.md` describes the *expected* shallow-vs-expert path
  split (see below), not a measured pass rate, and no specific probe
  outcome is promised anywhere in the shipped bundle.
- The run audit and human review stages, which only happen after
  submission.

## Expected shallow-vs-expert path (reasoning, not a measured probe)

A solver that runs the shipped package's own two interfaces against
scenarios it constructs itself can build exactly the same differential
check used to validate this bundle (continuous vs. checkpoint+resume
on the same scenario) without needing the hidden suite at all -- both
interfaces are fully public. The two defects don't announce
themselves: nothing crashes, and on most inputs the checkpoint+resume
path already agrees with the continuous path by coincidence (there's
no time gap to expose staleness, or no simultaneous completion to
expose the boundary bug). A shallow attempt that fixes whichever
defect its own ad hoc testing happens to surface first, confirms most
things now pass, and stops there plausibly leaves the other defect in
place -- which is exactly what the ablation table shows happening when
each defect is fixed in isolation. Reaching 15/15 requires either
constructing test cases deliberately shaped to expose *both* failure
modes (a genuine simultaneous-completion boundary is not a case most
people would think to construct without first noticing something is
still failing and asking why) or reading both `run_until` and `resume`
carefully enough to notice the state-shape and code-path asymmetry
directly. No specific pass rate is promised or assumed anywhere in
this bundle; this describes the reasoning behind the design, which is
the only thing available to state before the real probes run.
