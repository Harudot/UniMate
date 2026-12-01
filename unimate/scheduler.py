"""Deterministic, deadline-aware allocation in student-local wall-clock minutes."""
from datetime import date, timedelta

from .student import WEEKDAYS

PRIORITY = {"urgent": 0, "high": 1, "normal": 2, "low": 3}


def minute(value):
    hour, part = map(int, value.split(":"))
    return 60 * hour + part


def clock(value):
    return f"{value // 60:02d}:{value % 60:02d}"


def windows(profile, day):
    weekday = WEEKDAYS[date.fromisoformat(day).weekday()]
    available = sorted((minute(b["start"]), minute(b["end"]))
                       for b in profile.get("weekly_availability", []) if b["weekday"] == weekday)
    merged = []
    for start, end in available:
        if merged and start <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], end))
        else:
            merged.append((start, end))
    fixed = [(minute(b["start"]), minute(b["end"])) for b in profile.get("fixed_commitments", [])
             if b.get("weekday") == weekday or b.get("date") == day]
    return merged, fixed


def gaps(available, occupied, earliest=0):
    for start, end in available:
        cursor = max(start, earliest)
        for left, right in sorted(occupied):
            if left >= end:
                break
            if right > cursor:
                if left > cursor:
                    yield cursor, left
                cursor = max(cursor, right)
        if cursor < end:
            yield cursor, end


def scheduled(task):
    return task["status"] != "cancelled" and task["start_minute"] is not None


def conflicts(tasks, dependencies, profile, dates=None):
    issues = set()
    rows = {t["id"]: t for t in tasks}
    blocks = {}
    for t in tasks:
        if not scheduled(t):
            continue
        day, start = t["scheduled_date"], t["start_minute"]
        if dates is not None and day not in dates:
            continue
        end = t["end_minute"] + t["break_after"]
        available, fixed = windows(profile, day)
        if not any(a <= start and end <= b for a, b in available):
            issues.add(f"Task #{t['id']} is outside availability on {day}.")
        if any(start < b and a < end for a, b in fixed):
            issues.add(f"Task #{t['id']} overlaps a fixed commitment on {day}.")
        for a, b, other in blocks.setdefault(day, []):
            if start < b and a < end:
                first, second = sorted((other, t["id"]))
                issues.add(f"Tasks #{first} and #{second} overlap on {day}.")
        blocks[day].append((start, end, t["id"]))
        if t["status"] == "pending":
            for pre in dependencies.get(t["id"], ()):
                p = rows[pre]
                if p["status"] == "completed":
                    continue
                if not scheduled(p) or (p["scheduled_date"], p["end_minute"]) > (day, start):
                    issues.add(f"Task #{t['id']} must follow prerequisite #{pre}.")
    return issues


def plan(tasks, dependencies, profile, first, days, now, cutoff, replan):
    dates = [(date.fromisoformat(first) + timedelta(days=i)).isoformat() for i in range(days)]
    day_limit = profile.get("daily_workload_minutes", 1440)
    week_limit = round(profile["available_study_hours"] * 60) if "available_study_hours" in profile else 10080
    rows = {t["id"]: t for t in tasks}
    queue = {}
    retained = []
    displaced = []
    for t in tasks:
        in_window = t["scheduled_date"] in dates
        can_move = replan and in_window and (t["scheduled_date"], t["start_minute"] or 0) >= now
        if t["status"] == "pending" and t["scheduled_date"] <= dates[-1] and (not scheduled(t) or can_move):
            queue[t["id"]] = t
            if scheduled(t):
                displaced.append(t["id"])
        else:
            retained.append(t)
    budgets = {d: 0 for d in dates}
    week_minutes = {}
    occupied = {}
    availability = {}
    for d in dates:
        availability[d], occupied[d] = windows(profile, d)
    for t in retained:
        if not scheduled(t):
            continue
        d = t["scheduled_date"]
        duration = t["end_minute"] - t["start_minute"]
        year, week, _ = date.fromisoformat(d).isocalendar()
        week_minutes[year, week] = week_minutes.get((year, week), 0) + duration
        if d in budgets:
            budgets[d] += duration
            occupied[d].append((t["start_minute"], t["end_minute"] + t["break_after"]))
    capacity = {d: sum(end-start for start, end in gaps(availability[d], occupied[d],
                cutoff[1] if d == cutoff[0] else 0)) for d in dates}
    # Pull prerequisite urgency forward so an urgent dependent is not starved.
    rank = {i: (t["due_date"] or "9999-12-31", PRIORITY[t["priority"]], i) for i, t in queue.items()}
    for _ in range(len(queue)):
        changed = False
        for child, parents in dependencies.items():
            for parent in parents:
                if child in rank and parent in rank and rank[child][:2] < rank[parent][:2]:
                    rank[parent] = (*rank[child][:2], parent)
                    changed = True
        if not changed:
            break
    assigned = {}
    skipped = {}
    break_minutes = profile.get("break_minutes", 0)
    soon = min(date.max.toordinal(), date.fromisoformat(first).toordinal() + 1)
    while queue:
        ready = [i for i in queue if all(p not in queue for p in dependencies.get(i, ()))]
        if not ready:
            skipped.update({i: "Dependencies form a cycle." for i in queue})
            break
        i = min(ready, key=rank.get)
        task = queue.pop(i)
        parents = [rows[p] for p in dependencies.get(i, ())]
        unfinished = [p for p in parents if p["status"] != "completed"]
        if any(p["id"] not in assigned and (p["id"] in skipped or not scheduled(p)) for p in unfinished):
            skipped[i] = "A prerequisite is incomplete and has no usable slot. Finish or schedule it first."
            continue
        duration = task["estimated_minutes"]
        if duration is None:
            skipped[i] = "Set an estimated duration before scheduling."
            continue
        earliest = max([cutoff] + [(p["scheduled_date"], p["end_minute"]) for p in
                       (assigned.get(t["id"], t) for t in unfinished)])
        options = []
        for day in dates:
            if day < max(earliest[0], task["scheduled_date"]) or (task["due_date"] and day > task["due_date"]):
                continue
            year, week, _ = date.fromisoformat(day).isocalendar()
            key = (year, week)
            if budgets[day] + duration > day_limit or week_minutes.get(key, 0) + duration > week_limit:
                continue
            for start, end in gaps(availability[day], occupied[day], earliest[1] if day == earliest[0] else 0):
                if start + duration + break_minutes <= end:
                    options.append((budgets[day], day, start, key))
                    break
        if not options:
            if task["due_date"] and task["due_date"] < max(task["scheduled_date"], cutoff[0]):
                skipped[i] = "Deadline precedes the remaining planning window. Agree on a new deadline or track this as overdue."
            else:
                skipped[i] = ("No contiguous slot fits the task and break within the planning horizon, availability and workload limits. "
                              "Free a longer block, split the task, or negotiate the deadline.")
            continue
        # Tight deadlines and dependency chains get earliest feasible time.
        urgent = (task["due_date"] is not None and date.fromisoformat(task["due_date"]).toordinal() <= soon) or any(
            i in ps for ps in dependencies.values())
        _, day, start, key = min(options, key=(lambda o: (o[1], o[2])) if urgent else None)
        end = start + duration
        assigned[i] = {"id": i, "title":task["title"], "scheduled_date":day, "start_minute":start,
                       "end_minute":end, "break_after":break_minutes,
                       "start":clock(start), "end":clock(end), "break_until":clock(end+break_minutes)}
        occupied[day].append((start, end + break_minutes))
        budgets[day] += duration
        week_minutes[key] = week_minutes.get(key, 0) + duration
    final = retained + [{**rows[i], **b} for i, b in assigned.items()]
    final += [{**rows[i], "start_minute":None,"end_minute":None,"break_after":0}
              for i in skipped]
    return {"start":first, "days":days, "blocks":list(assigned.values()),
            "existing_blocks":[{"id":t["id"],"title":t["title"],"scheduled_date":t["scheduled_date"],
                                "start":clock(t["start_minute"]),"end":clock(t["end_minute"]),
                                "break_until":clock(t["end_minute"]+t["break_after"])}
                               for t in retained if scheduled(t) and t["scheduled_date"] in dates],
            "unschedule":sorted(set(displaced)-assigned.keys()),
            "unscheduled":[{"id":i,"title":rows[i]["title"],"reason":reason} for i,reason in skipped.items()],
            "available_minutes":capacity, "planned_work_minutes":budgets,
            "conflicts":sorted(conflicts(final, dependencies, profile, set(dates)))}
