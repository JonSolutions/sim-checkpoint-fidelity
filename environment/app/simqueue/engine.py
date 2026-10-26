"""
Priority-with-aging queueing engine with checkpoint/resume support.

See the package's public contract for the disclosed scheduling rules
(effective-priority formula, same-instant event ordering, assignment
procedure, and the checkpoint/resume fidelity requirement). This module
implements run_continuous, run_until, and resume.
"""
from __future__ import annotations


def _effective_priority(job, t, classes):
    cls = classes[job["class"]]
    return cls["base_priority"] - cls["aging_rate"] * (t - job["arrival_time"])


def _sort_key(job, t, classes):
    # Waiting-job records loaded back from a checkpoint carry their own
    # priority figure (computed once, when the checkpoint was taken) so
    # resuming doesn't need to redo that arithmetic for jobs that were
    # already waiting -- only freshly-arriving jobs need it computed
    # against the current clock.
    if "priority" in job:
        return (job["priority"], job.get("arrival_time", 0.0), job["id"])
    return (_effective_priority(job, t, classes), job["arrival_time"], job["id"])


class _Sim:
    def __init__(self, classes, num_servers):
        self.classes = classes
        self.idle = set(range(num_servers))
        self.busy = {}
        self.waiting = []
        self.completed = []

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
        while True:
            t_next = self._next_event_time(future_arrivals)
            if t_next is None:
                break
            if stop_at is not None and t_next >= stop_at:
                break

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


def _export_waiting(waiting, t, classes):
    # Fold each still-waiting job's current standing into the checkpoint
    # once, at export time, so a resumed process has an immediately
    # usable ranking without re-deriving it from the class table.
    out = []
    for j in waiting:
        out.append({
            "id": j["id"],
            "service_time": j["service_time"],
            "priority": _effective_priority(j, t, classes) if "priority" not in j else j["priority"],
        })
    return out


def _export_busy(busy):
    # Servers that came free most recently are the ones a resumed
    # process is most likely to need to reason about first, so they're
    # written first.
    return {str(sid): busy[sid] for sid in sorted(busy.keys(), reverse=True)}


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
        "busy": _export_busy(sim.busy),
        "waiting": _export_waiting(sim.waiting, until, scenario["classes"]),
    }
    return {"schedule": sim.completed, "state": state}


def resume(state, remaining_jobs, until=None):
    sim = _Sim(state["classes"], state["servers"])
    sim.idle = set(state["idle_servers"])
    sim.waiting = [dict(j) for j in state["waiting"]]

    # Any server whose completion lands exactly on the checkpoint clock
    # was already finished as of the snapshot; catch those up before
    # falling into the ordinary event loop so the loop only ever sees
    # servers that are genuinely still running.
    pending_busy = {int(sid): dict(rec) for sid, rec in state["busy"].items()}
    freed = []
    for sid, rec in pending_busy.items():
        if rec["completion_time"] == state["sim_time"]:
            sim.completed.append({
                "id": rec["job_id"],
                "start_time": rec["start_time"],
                "server": sid,
                "completion_time": state["sim_time"],
            })
            freed.append(sid)
        else:
            sim.busy[sid] = rec
    for sid in freed:
        sim.idle.add(sid)
    if freed:
        idle_order = list(dict.fromkeys(freed + sorted(sim.idle - set(freed))))
        while idle_order and sim.waiting:
            sim.waiting.sort(key=lambda j: _sort_key(j, state["sim_time"], sim.classes))
            job = sim.waiting.pop(0)
            server = idle_order.pop(0)
            sim.idle.discard(server)
            sim.busy[server] = {
                "job_id": job["id"],
                "start_time": state["sim_time"],
                "completion_time": state["sim_time"] + job["service_time"],
            }

    arrivals = _prep_arrivals(remaining_jobs)
    sim.run(arrivals, stop_at=until)

    if until is None:
        return {"schedule": sim.completed}

    new_state = {
        "sim_time": until,
        "servers": state["servers"],
        "classes": state["classes"],
        "idle_servers": sorted(sim.idle),
        "busy": _export_busy(sim.busy),
        "waiting": _export_waiting(sim.waiting, until, state["classes"]),
    }
    return {"schedule": sim.completed, "state": new_state}
