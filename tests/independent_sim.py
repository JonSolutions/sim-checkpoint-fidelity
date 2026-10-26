"""
Independent continuous-mode simulator, used ONLY as ground truth for
`run_continuous`. Never imported by, or copied from, solution/. This
implements the same disclosed rules with a genuinely different
mechanism than the reference (a lazily-growing heapq event queue that
pushes a completion event only once a job is actually assigned, rather
than the reference's repeated linear scan over currently-busy servers
and the next pending arrival) so a bug shared between "the reference's
approach" and "the repaired package's approach" isn't laundered through
to this ground truth by construction.

This module has no notion of checkpointing at all -- it only answers
"what does a fully continuous run of this scenario produce", which is
compared against the repaired package's own run_continuous output.
Checkpoint/resume fidelity is checked separately, as a self-consistency
property of the repaired package (see checker.py), never against this
module.
"""
import heapq


def run_continuous_independent(scenario):
    classes = scenario["classes"]
    num_servers = scenario["servers"]

    heap = []  # (time, rank, seq, kind, payload) -- rank 0=completion, 1=arrival
    seq = 0
    for j in scenario["jobs"]:
        heapq.heappush(heap, (j["arrival_time"], 1, seq, "arrival", dict(j)))
        seq += 1

    idle = set(range(num_servers))
    busy = {}
    waiting = []
    completed = []

    def priority(job, t):
        cls = classes[job["class"]]
        return (cls["base_priority"] - cls["aging_rate"] * (t - job["arrival_time"]),
                job["arrival_time"], job["id"])

    while heap:
        t = heap[0][0]
        batch = []
        while heap and heap[0][0] == t:
            batch.append(heapq.heappop(heap))

        for e in sorted((b for b in batch if b[3] == "completion"), key=lambda b: b[4]["server"]):
            info = e[4]
            completed.append({
                "id": info["job_id"], "start_time": info["start_time"],
                "server": info["server"], "completion_time": t,
            })
            idle.add(info["server"])
            busy.pop(info["server"], None)

        for e in (b for b in batch if b[3] == "arrival"):
            j = e[4]
            waiting.append({"id": j["id"], "arrival_time": j["arrival_time"],
                             "class": j["class"], "service_time": j["service_time"]})

        while idle and waiting:
            best = min(waiting, key=lambda j: priority(j, t))
            waiting.remove(best)
            server = min(idle)
            idle.discard(server)
            comp_t = t + best["service_time"]
            busy[server] = True
            heapq.heappush(heap, (comp_t, 0, seq, "completion",
                                   {"server": server, "job_id": best["id"], "start_time": t}))
            seq += 1

    return {"schedule": completed}
