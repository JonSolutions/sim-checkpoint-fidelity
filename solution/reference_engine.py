"""
Reference implementation of the priority-with-aging queueing engine,
including a correct checkpoint/resume path.

Disclosed rules (see instruction.md):
  - effective_priority(job, t) = base_priority[class] - aging_rate[class] * (t - arrival_time)
    lower value is served first.
  - at any instant, all completions at that instant are applied (servers
    freed, jobs marked done) before any arrivals at that same instant
    join the waiting pool.
  - assignment at a decision instant repeatedly picks the single best
    waiting job (lowest effective_priority, ties broken by earlier
    arrival_time, then lexicographically smaller id) for the single
    lowest-numbered idle server, until no idle servers or no waiting
    jobs remain.
  - non-preemptive: once started a job runs for exactly its service_time.
  - resuming from a checkpoint at time T, given the jobs that arrive
    after T, must reproduce exactly the schedule a continuous run would
    have produced, including when the checkpoint lands on a simultaneous
    multi-server completion, and including across a second checkpoint
    taken during the resumed run.

The correctness here is: state exported at a checkpoint carries only
raw ingredients (arrival_time, class) for waiting jobs -- never a
precomputed effective_priority -- so resume always recomputes priority
against the *current* simulation time, and idle servers are always
recorded and iterated in sorted numeric order, both at steady state and
at the checkpoint boundary itself, so a simultaneous multi-server
completion is reconstructed identically to how the continuous run
would have processed it.
"""
from __future__ import annotations


def _effective_priority(job, t, classes):
    cls = classes[job["class"]]
    return cls["base_priority"] - cls["aging_rate"] * (t - job["arrival_time"])


def _sort_key(job, t, classes):
    return (_effective_priority(job, t, classes), job["arrival_time"], job["id"])


class _Sim:
    """Internal, in-memory simulation core shared by run_continuous,
    run_until, and resume. Never exposed directly to callers."""

    def __init__(self, classes, num_servers):
        self.classes = classes
        self.idle = set(range(num_servers))
        self.busy = {}   # server_id -> {"job_id","start_time","completion_time"}
        self.waiting = []  # raw job dicts: id, arrival_time, class
        self.completed = []  # records produced during THIS call only

    def _assign(self, t):
        while self.idle and self.waiting:
            self.waiting.sort(key=lambda j: _sort_key(j, t, self.classes))
            job = self.waiting.pop(0)
            server = min(self.idle)
            self.idle.discard(server)
            self.busy[server] = {
                "job_id": job["id"],
                "start_time": t,
                "completion_time": t + job["service_time"],
            }

    def _next_event_time(self, future_arrivals):
        candidates = []
        if future_arrivals:
            candidates.append(future_arrivals[0]["arrival_time"])
        for rec in self.busy.values():
            candidates.append(rec["completion_time"])
        return min(candidates) if candidates else None

    def run(self, future_arrivals, stop_at=None):
        """Advance the simulation, processing every event with time
        strictly less than stop_at (or forever, if stop_at is None,
        until nothing is left to do) -- an event landing exactly at
        stop_at is left unprocessed, for whichever call receives that
        instant as its own state["sim_time"]/until boundary to resolve.
        future_arrivals is consumed (mutated) in place, already sorted
        by (arrival_time, id)."""
        while True:
            t_next = self._next_event_time(future_arrivals)
            if t_next is None:
                break
            if stop_at is not None and t_next >= stop_at:
                break

            # all completions at t_next, in server-id order
            for sid in sorted(self.busy.keys()):
                rec = self.busy[sid]
                if rec["completion_time"] == t_next:
                    self.completed.append({
                        "id": rec["job_id"],
                        "start_time": rec["start_time"],
                        "server": sid,
                        "completion_time": t_next,
                    })
            done_servers = [sid for sid, rec in self.busy.items() if rec["completion_time"] == t_next]
            for sid in done_servers:
                del self.busy[sid]
                self.idle.add(sid)

            # then all arrivals at t_next
            while future_arrivals and future_arrivals[0]["arrival_time"] == t_next:
                self.waiting.append(future_arrivals.pop(0))

            self._assign(t_next)

        return t_next if stop_at is not None else stop_at


def _prep_arrivals(jobs):
    return sorted(
        [{"id": j["id"], "arrival_time": j["arrival_time"], "class": j["class"],
          "service_time": j["service_time"]} for j in jobs],
        key=lambda j: (j["arrival_time"], j["id"]),
    )


def run_continuous(scenario):
    sim = _Sim(scenario["classes"], scenario["servers"])
    arrivals = _prep_arrivals(scenario["jobs"])
    sim.run(arrivals, stop_at=None)
    return {"schedule": sim.completed}


def run_until(scenario, until):
    sim = _Sim(scenario["classes"], scenario["servers"])
    arrivals = _prep_arrivals(scenario["jobs"])
    sim.run(arrivals, stop_at=until)
    state = {
        "sim_time": until,
        "servers": scenario["servers"],
        "classes": scenario["classes"],
        "idle_servers": sorted(sim.idle),
        "busy": {str(sid): rec for sid, rec in sim.busy.items()},
        "waiting": [{"id": j["id"], "arrival_time": j["arrival_time"], "class": j["class"],
                     "service_time": j["service_time"]} for j in sim.waiting],
    }
    return {"schedule": sim.completed, "state": state}


def resume(state, remaining_jobs, until=None):
    sim = _Sim(state["classes"], state["servers"])
    sim.idle = set(state["idle_servers"])
    sim.busy = {int(sid): dict(rec) for sid, rec in state["busy"].items()}
    sim.waiting = [dict(j) for j in state["waiting"]]

    arrivals = _prep_arrivals(remaining_jobs)
    sim.run(arrivals, stop_at=until)

    if until is None:
        return {"schedule": sim.completed}

    new_state = {
        "sim_time": until,
        "servers": state["servers"],
        "classes": state["classes"],
        "idle_servers": sorted(sim.idle),
        "busy": {str(sid): rec for sid, rec in sim.busy.items()},
        "waiting": [{"id": j["id"], "arrival_time": j["arrival_time"], "class": j["class"],
                     "service_time": j["service_time"]} for j in sim.waiting],
    }
    return {"schedule": sim.completed, "state": new_state}
