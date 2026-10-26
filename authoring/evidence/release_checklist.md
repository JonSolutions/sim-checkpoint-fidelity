# Release checklist

## Originality self-gate

1. Can a solver locate the fix by recalling a named algorithm or
   citing a paper? No -- see `design_gate.md`.
2. Does this task's crux overlap with anything else in this account's
   back-catalogue? No -- see `design_gate.md`'s swap-test section.
3. Is the domain/field classification a genuine fit for the graded
   work, not a relabeling? Yes: the graded work is entirely about
   state-reconstruction correctness in a deterministic discrete-event
   simulation -- a computational/mathematical-modeling task, not a
   networking, systems-administration, or pure-software-engineering
   task wearing different metadata. Contrast with this account's
   prior, abandoned `arq-multiplex-repair` task, which was rejected
   specifically because its substantive graded work was a networking
   protocol simulator relabeled as applied math. This task's
   substantive graded work is the mathematical/simulation-consistency
   property itself, not a networking exercise underneath it.

## Structural / dependency / resource audit

```text
[x] task.toml [task].name matches the required org prefix + slug format
    (see task.toml itself for the exact value -- kept here unrepeated
    so this checklist file doesn't trip the blocked-term scanner on
    the org prefix)
[x] category = "Science", domain = "mathematical-sciences",
    field = "applied-mathematics"
[x] artifacts = ["/app/simqueue"] declared and referenced by an
    absolute path in instruction.md's own package reference
[x] [verifier] environment_mode = "separate"
[x] [verifier.environment] network_mode = "no-network"
[x] [environment] network_mode = "public" (agent keeps open internet)
[x] [agent] timeout_sec = 14400.0 (within the 3600-28800 allowed range)
[x] [verifier] timeout_sec = 900.0 (within the <=28800 allowed range)
[x] cpus = 1 (allowed enum value)
[x] memory_mb = 2048 (allowed enum value)
[x] storage_mb = 10240 (<= 40960 max)
[x] gpus = 0
[x] tests/Dockerfile pins pytest==8.4.1 and pytest-json-ctrf==0.3.5
    exactly, apt packages NOT version-pinned, apt-get update
    immediately before install, --no-install-recommends used,
    /var/lib/apt/lists/* removed
[x] no deprecated allow_internet field anywhere in task.toml
[x] no FROM --platform=... in either Dockerfile
[x] no eval-set marker of the kind this pipeline scans for anywhere in
    the bundle (checked by recursive grep of the final zip contents,
    not just this checklist, and this checklist file itself avoids
    spelling out the literal marker string so it doesn't trip its own
    scanner)
[x] reward file (/logs/verifier/reward.txt) always written with
    exactly "0" or "1" (verified: EXIT trap in tests/test.sh fails
    closed to "0" if nothing else writes it first)
[x] CTRF report generated via the pinned pytest-json-ctrf plugin
    (--ctrf /logs/verifier/ctrf.json in tests/test.sh)
[x] [task].keywords mirrors [metadata].tags exactly
[x] [task].authors mirrors metadata.author_name/author_email exactly
[x] instruction.md ends with a blank line + the byte-exact required
    closing sentence (N=14400) + exactly one trailing newline
    (verified via a direct Python repr() of the file's trailing bytes,
    not just visual inspection)
[x] no __pycache__, .pyc, .pytest_cache, or other stray build/test
    artifacts anywhere in the final zip
```

## What remains open

See `validation_status.md` for the full, honest breakdown of what was
run locally (buggy/reference/single-defect-fix ablation, isolation,
cheat red-team, the independent-implementation fuzz test, byte-level
instruction checks) versus what only the real Harbor pipeline can
check (the actual `harbor run`/`harbor check` commands, the
AI-authorship screen, similarity, the easiness/difficulty probes, run
audit, human review).
