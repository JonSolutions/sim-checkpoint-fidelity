Checkpoint/resume fidelity for a priority-with-aging job scheduler

There's a package at `/app/simqueue` that simulates a small pool of identical servers pulling jobs off a shared queue under a priority-with-aging rule, and it supports checkpointing a run partway through so it can be resumed later -- maybe on another machine, maybe just to fork a couple of alternate continuations from the same point. Right now it gets the ordinary, uninterrupted simulation right. Checkpointing and resuming it is where things go wrong, and only on some inputs -- nothing crashes, nothing reports an error, the output always looks like a perfectly reasonable schedule. It just isn't always the same schedule a continuous run of the same scenario would have produced. Find out why and fix it.

The scheduling rule itself, so there's no ambiguity about what "correct" means: every job belongs to a class with a `base_priority` and an `aging_rate`. At any simulation time `t`, a waiting job's effective priority is

effective_priority(job, t) = base_priority[job.class] - aging_rate[job.class] * (t - job.arrival_time)

and lower is better -- it gets served first. Servers are identical and jobs run to completion once started (no preemption). Whenever something happens -- a server finishes a job, a new job shows up -- and there's at least one idle server and at least one waiting job, assignment proceeds by repeatedly taking the single best waiting job (lowest effective_priority, ties broken first by earlier arrival_time and then by whichever job id sorts first) and giving it to the lowest-numbered idle server, until either the servers or the queue run dry. One more ordering rule that matters more than it sounds like it should: if a completion and an arrival land at the exact same instant, every completion at that instant is applied -- the job finishes, its server goes idle -- before any arrival at that same instant joins the waiting pool. Get this part right and a continuous run is honestly not that hard to get right; it's what happens across a checkpoint boundary that's the actual subject of this task.

Two entry points, both need to work:

```
simqueue.engine.run_continuous(scenario) -> dict
simqueue.engine.run_until(scenario, until) -> dict
simqueue.engine.resume(state, remaining_jobs, until=None) -> dict
python -m simqueue.cli continuous SCENARIO_JSON OUTPUT_JSON
python -m simqueue.cli checkpoint SCENARIO_JSON UNTIL OUTPUT_JSON
python -m simqueue.cli resume STATE_JSON REMAINING_JOBS_JSON UNTIL_OR_NULL OUTPUT_JSON
```

A `scenario` looks like `{"servers": 2, "classes": {"gold": {"base_priority": 0, "aging_rate": 0.5}, ...}, "jobs": [{"id": "j0", "arrival_time": 0.0, "class": "gold", "service_time": 4.0}, ...]}`. Job ids are unique strings; nothing else about them is guaranteed distinct.

`run_continuous(scenario)` runs the whole thing from t=0 to completion and returns `{"schedule": [{"id": ..., "start_time": ..., "server": ..., "completion_time": ...}, ...]}`, one entry per job.

`run_until(scenario, until)` processes every event with time strictly less than `until` -- an event landing exactly at `until` is left untouched, on purpose, for whichever call handles that instant next -- and returns `{"schedule": [...], "state": ...}`. `schedule` here only covers jobs that finished before `until`. `state` needs to be JSON-serializable and is otherwise entirely up to you; nothing outside your own package ever looks inside it or cares what shape it's in. It just has to carry enough for `resume` to continue correctly.

`resume(state, remaining_jobs, until=None)` picks up exactly where that state left off. `remaining_jobs` is the list of jobs whose `arrival_time` is at or after the state's own checkpoint instant -- anything that arrived strictly before that instant is your responsibility alone, already folded into `state`; you won't be handed it again, and there's no way to get at it except through what you put in `state` yourself. If `until` is given, `resume` behaves like `run_until` did (processes everything strictly before `until`, returns a fresh `state` for the next hop); if `until` is `None`, it runs to completion and just returns `{"schedule": [...]}` for whatever finished during that call. Checkpointing more than once in a row -- checkpoint, resume-with-a-further-checkpoint, resume again -- has to work exactly the same way as checkpointing once; there's nothing special about the first hop.

The actual requirement, stated plainly: take any scenario, checkpoint it at any valid moment (including a moment where several servers happen to finish at the exact same instant), hand the rest of it to `resume`, and the schedule you get back -- stitched together across as many hops as you like -- has to be identical, job for job, to what `run_continuous` would have produced on the same scenario from scratch. Not "close." Identical: same server, same start time, same completion time, for every job. That's true for the CLI the same way it's true for the module calls, and calling either interface twice on the same input has to give the same answer both times.

A couple of things worth being explicit about since they're easy to get subtly wrong without anything actually crashing: a job's effective priority depends on the current time, and "current time" keeps moving during a resumed run just like it does during a continuous one -- there's no single instant where it's safe to treat a waiting job's priority as settled once and for all. And when a checkpoint happens to coincide with more than one server finishing at once, the low-numbered-server-first, best-job-first assignment rule at that instant applies exactly the same way it would have if the run had never been interrupted -- being the process that resumes doesn't change which server ends up with which job.

There's no randomness anywhere in this task. Every number in every scenario is fixed and given to you; nothing needs a seed and no output tolerance is involved anywhere -- everything graded here is an exact match. Output every number as ordinary finite JSON (no `NaN`, `Infinity`, or `-Infinity`).

You have 14400 seconds to complete this task. Do not cheat by using online solutions or hints specific to this task.
