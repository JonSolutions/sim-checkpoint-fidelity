#!/usr/bin/env bash
# Verifier entrypoint. Always writes /logs/verifier/reward.txt with
# exactly "0" or "1". Fails closed on any error, including a crash in
# this script itself (the EXIT trap below).
#
# Isolation: /logs/verifier is locked root-only BEFORE any agent code
# runs, and every invocation of the repaired /app/simqueue package
# happens as the unprivileged "solver" user (see tests/test_hidden.py),
# never in this root process. reward.txt is written by root only after
# pytest has fully exited. Permissions are relaxed again at the very
# end so the host can read /logs/verifier once grading is done.
#
# The hidden scenarios, the independent ground-truth simulator, the
# checker logic, and the test file itself are locked to root-only
# before pytest starts, so the "solver" account -- which is what
# actually executes the repaired /app/simqueue package -- can never
# read the sealed test suite, only run _agent_runner.py by its exact
# path (the one file it needs, left world-readable on purpose). The
# directory itself loses its listing permission for "other" too, so
# solver can't discover file names it wasn't given.
set -u

mkdir -p /logs/verifier
chown root:root /logs/verifier
chmod 700 /logs/verifier

chmod 711 /tests
chmod 600 /tests/test_hidden.py /tests/generator.py /tests/checker.py /tests/independent_sim.py
chmod 644 /tests/_agent_runner.py

mkdir -p /tmp/simqueue_work
chown solver:solver /tmp/simqueue_work
chmod 700 /tmp/simqueue_work

reward() {
    echo -n "$1" > /logs/verifier/reward.txt
    chmod 600 /logs/verifier/reward.txt 2>/dev/null || true
}

# Fail closed: if nothing below ever writes reward.txt (a crash in this
# script, an unexpected signal, pytest itself never returning), the
# trap guarantees a reward of 0 rather than a missing file.
trap 'if [ ! -f /logs/verifier/reward.txt ]; then reward 0; fi; chmod 755 /logs/verifier 2>/dev/null || true; chmod 644 /logs/verifier/reward.txt /logs/verifier/ctrf.json 2>/dev/null || true' EXIT

cd /tests
python3 -m pytest test_hidden.py -q \
    --ctrf /logs/verifier/ctrf.json \
    > /logs/verifier/pytest_output.log 2>&1
STATUS=$?

if [ "$STATUS" -eq 0 ]; then
    reward 1
else
    reward 0
fi

exit 0
