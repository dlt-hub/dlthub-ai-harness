"""Compute a PAYG cost estimate from workspace facts, and print it or render it as HTML.

    uv run python <this folder>/payg_estimate.py summary reports/payg-estimate.json
    uv run python <this folder>/payg_estimate.py report reports/payg-estimate.json \\
        --out reports/payg-cost-estimate.html

Input (JSON):

    {
      "currency": "EUR",                           # "USD" (US) or "EUR" (EU): ask the user
      "rate_per_hour": 10,                         # from the Price section of SKILL.md
      "date": "2026-11-11",
      "title": "Acme analytics",                   # optional, shown in the report header
      "jobs": [
        {"name": "orders_sync",
         "schedule": {"every": 15, "unit": "minutes"},       # or "hours" / "days"
         "loading": "incremental",                           # the customer's answer; if
                                                             # unknown, leave out = incremental
         "size": "small", "multiplier": 1,                   # multiplier from the docs
         "runs": [{"minutes": 2.1, "status": "ok"},          # recent runs, copied as listed
                  {"minutes": 0.4, "status": "failed"}]},
        {"name": "products_snapshot", "schedule": {"cron": "0 3 * * *"},
         "loading": "full",                                  # reads everything on each run
         "size": "small", "multiplier": 1,
         "runs": [{"minutes": 12, "status": "ok"}]},
        {"name": "weekday_report", "schedule": {"cron": "0 9 * * 1-5"}, "loading": "full",
         "size": "small", "multiplier": 1,
         "assumed": {"avg_minutes": 10, "slow_minutes": 15}}, # customer's estimate, no runs yet
        {"name": "dashboard", "schedule": {"always_on_hours_per_day": 8},
         "size": "medium", "multiplier": 2},
        {"name": "job_inspector",                           # event trigger: job.fail
         "schedule": {"on_failure_of": ["orders_sync", "weekday_report"]},
         "size": "small", "multiplier": 1,                   # also on_success_of,
         "runs": [{"minutes": 0.7, "status": "ok"}]}         # on_completion_of
      ],                                                    # "schedule" may be a list: any
                                                            # trigger fires its own run
      "cost_options": [                            # required: changes that could lower the bill;
                                                   # the script computes what each saves
        {"job": "orders_sync", "schedule": {"every": 30, "unit": "minutes"}},
        {"job": "orders_sync", "size": "small", "multiplier": 1},
        {"job": "dashboard", "always_on_hours_per_day": 4},
        {"label": "Incremental loading for orders_sync", "unquantified": true}
      ],
      # or, when no change fits: "cost_options": [] and
      # "no_cost_options_reason": "Every job already runs daily on the smallest instance."
      "engineering": {"build_hours": 80,                 # optional: doing it yourself,
                      "maintenance_hours_per_month": 2,  # compared over the first year;
                      "hourly_rate": 90,                 # rate plus at least one of the
                      "servers_per_month": 90},          # hours; the rest may be left out
      "notes": ["Durations from the last 20 runs per job."]             # optional, no numbers
    }

Standard library plus croniter, which ships with dlt, so every dlt workspace has it.
"""

import argparse
import html
import json
import math
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from string import Template

from croniter import croniter

TEMPLATE = Path(__file__).with_name("report-template.html")
DAYS_PER_MONTH = 365 / 12  # the average month, so monthly and yearly crons count right
MINUTES_PER_MONTH = DAYS_PER_MONTH * 24 * 60
CRON_YEAR = 2026  # any non-leap year: every date and month once
UNIT_MINUTES = {"minutes": 1, "hours": 60, "days": 1440}
WHAT_IF_SCHEDULES = [
    ("Every 15 min", {"every": 15, "unit": "minutes"}),
    ("Hourly", {"every": 1, "unit": "hours"}),
    ("Every 6 h", {"every": 6, "unit": "hours"}),
    ("Daily", {"every": 1, "unit": "days"}),
]
FEW_RUNS = 5
# an incremental run: a fixed part (start-up, schema checks) plus a part that grows with the
# data since the last run, i.e. with the time between runs. Twice as often: 0.2 + 0.8 / 2 = 60%
FIXED_SHARE = 0.2
LOADING = ("incremental", "full")  # whether a run reads only new data or everything
CURRENCIES = {"USD": "$", "EUR": "€"}  # the workspace's region decides: US dollars, EU euros
# pay-as-you-go fits under this many charged runtime hours a month; at or above it the report
# suggests talking to dltHub about an annual plan. Never printed in the report.
STEADY_USAGE_HOURS = 120


def _count_cron_runs_per_day(expr: str) -> list[int]:
    """Runs on each day of a full year, so every month and every day of the month counts."""
    if len(expr.split()) != 5 or not croniter.is_valid(expr):
        raise ValueError(f"schedule cron {expr!r} is not a valid 5-field cron")
    minute, hour = croniter.expand(expr)[0][:2]
    per_day_max = (60 if minute == ["*"] else len(minute)) * (24 if hour == ["*"] else len(hour))
    first = datetime(
        CRON_YEAR,
        1,
        1,
        0 if hour == ["*"] else hour[0],
        0 if minute == ["*"] else minute[0],
        tzinfo=timezone.utc,
    )
    days = (date(CRON_YEAR + 1, 1, 1) - date(CRON_YEAR, 1, 1)).days
    # whether the job runs on a day only depends on the day fields, so check its first time
    return [
        per_day_max if croniter.match(expr, first + timedelta(days=d)) else 0 for d in range(days)
    ]


def _describe_cron(expr: str) -> str:
    per_day = _count_cron_runs_per_day(expr)
    days = set(per_day)
    if len(days) == 1:  # the same number of runs every day
        k = per_day[0]
        return "daily" if k == 1 else "hourly" if k == 24 else f"{k}× a day"
    per_year = sum(per_day)
    if per_year < 12:
        return f"{per_year}× a year"
    return f"{_format_number(per_year / 12)}× a month"


# event triggers, as the platform names them: job.success, job.fail, job.completed
EVENTS = {"on_success_of": "succeeds", "on_failure_of": "fails", "on_completion_of": "finishes"}


def _get_triggers(schedule: dict | list) -> list[dict]:
    """A job's triggers; a list means any of them starts its own run."""
    triggers = schedule if isinstance(schedule, list) else [schedule]
    if not triggers or any(not isinstance(t, dict) for t in triggers):
        raise ValueError(f"schedule {schedule!r} needs one trigger or a list of triggers")
    if isinstance(schedule, list) and any("always_on_hours_per_day" in t for t in triggers):
        raise ValueError(
            f"schedule {schedule!r}: always_on_hours_per_day is a schedule of its own, not one of"
            " several triggers"
        )
    return triggers


def _get_event(trigger: dict) -> tuple[str, list[str]] | None:
    """The event and the upstream job names of an event trigger, or None for a time trigger."""
    for key in EVENTS:
        if key in trigger:
            names = trigger[key]
            names = [names] if isinstance(names, str) else list(names)
            if not names:
                raise ValueError(f"trigger {trigger!r} names no upstream job")
            return key, names
    return None


def _is_always_on(schedule: dict | list) -> bool:
    return isinstance(schedule, dict) and "always_on_hours_per_day" in schedule


def count_runs_per_month(schedule: dict) -> float:
    """Runs in an average month for a time trigger; always-on jobs have none."""
    if _get_event(schedule):
        raise ValueError("event triggers depend on other jobs; their runs come from estimate()")
    if "always_on_hours_per_day" in schedule:
        return 0
    if "cron" in schedule:
        return sum(_count_cron_runs_per_day(schedule["cron"])) / 12
    unit = schedule.get("unit")
    if "every" not in schedule or unit not in UNIT_MINUTES:
        raise ValueError(f"schedule {schedule!r} needs 'every' and a unit in {list(UNIT_MINUTES)}")
    every = float(schedule["every"])
    if every <= 0:
        raise ValueError(f"schedule {schedule!r} needs a positive 'every'")
    return MINUTES_PER_MONTH / (every * UNIT_MINUTES[unit])


def describe_schedule(schedule: dict | list) -> str:
    if isinstance(schedule, list):
        return " + ".join(describe_schedule(t) for t in _get_triggers(schedule))
    event = _get_event(schedule)
    if event:
        return f"when {' or '.join(event[1])} {EVENTS[event[0]]}"
    if "always_on_hours_per_day" in schedule:
        return "always on"
    if "cron" in schedule:
        return _describe_cron(schedule["cron"])
    n, unit = schedule["every"], schedule["unit"]
    if unit == "minutes":
        return f"every {_format_number(n)} min"
    if unit == "hours":
        return "hourly" if n == 1 else f"every {_format_number(n)} h"
    return "daily" if n == 1 else f"every {_format_number(n)} days"


def compute_run_stats(job: dict) -> dict:
    """Average and slow run time, failure share and failed-run time from raw runs."""
    if "assumed" in job:
        a = job["assumed"]
        avg = float(a["avg_minutes"])
        slow = float(a.get("slow_minutes", avg))
        share = float(a.get("failed_share", 0))
        return {
            "avg_min": avg,
            "slow_min": slow,
            "failed_share": share,
            # a failed run is billed for the time it ran; without data, assume a full run
            "failed_min": float(a.get("failed_minutes", avg)) if share else 0.0,
            "sample": 0,
            "few_runs": False,
            "assumed": True,
            "never_succeeded": False,
        }
    runs = job.get("runs") or []
    ok = sorted(float(r["minutes"]) for r in runs if r.get("status", "ok") == "ok")
    failed = [float(r["minutes"]) for r in runs if r.get("status", "ok") != "ok"]
    if not runs:
        raise ValueError(
            f"job {job.get('name', '?')!r} has no runs; ask the customer for run time"
            " and pass it as 'assumed'"
        )
    if not ok:
        # every run failed: it is billed for the failed time; its cost once it works is unknown
        return {
            "avg_min": 0.0,
            "slow_min": 0.0,
            "failed_share": 1.0,
            "failed_min": sum(failed) / len(failed),
            "sample": len(runs),
            "few_runs": False,
            "assumed": False,
            "never_succeeded": True,
        }
    few = len(ok) < FEW_RUNS
    slow = ok[-1] if few else ok[math.ceil(0.9 * len(ok)) - 1]  # 90th percentile, nearest rank
    return {
        "avg_min": sum(ok) / len(ok),
        "slow_min": slow,
        "failed_share": len(failed) / len(runs),
        "failed_min": sum(failed) / len(failed) if failed else 0.0,
        "sample": len(runs),
        "few_runs": few,
        "assumed": False,
        "never_succeeded": False,
    }


def _compute_hours(
    runs: float, schedule: dict | list, stats: dict | None, multiplier: float
) -> tuple[float, float]:
    """Charged hours per month, expected and heavy month."""
    if _is_always_on(schedule):
        h = float(schedule["always_on_hours_per_day"]) * DAYS_PER_MONTH * multiplier
        return h, h
    assert stats is not None
    failed_h = runs * stats["failed_share"] * stats["failed_min"] / 60
    ok_runs = runs * (1 - stats["failed_share"])  # failed runs are counted once, above
    expected = (ok_runs * stats["avg_min"] / 60 + failed_h) * multiplier
    high = (ok_runs * stats["slow_min"] / 60 + failed_h) * multiplier
    return expected, high


def _has_time_trigger(schedule: dict | list) -> bool:
    return not _is_always_on(schedule) and any(not _get_event(t) for t in _get_triggers(schedule))


def _rescales(job: dict, schedule: dict | list) -> bool:
    """Whether the job's run time follows a new schedule: incremental and time-triggered only."""
    if job.get("loading", "incremental") != "incremental" or job["stats"] is None:
        return False
    return not any(_get_event(t) for s in (job["schedule"], schedule) for t in _get_triggers(s))


def _scale_run_times(stats: dict, old_runs: float, new_runs: float) -> dict:
    """Run times when the job runs new_runs instead of old_runs times a month."""
    if not old_runs or not new_runs or old_runs == new_runs:
        return stats
    factor = FIXED_SHARE + (1 - FIXED_SHARE) * old_runs / new_runs
    return {**stats, "avg_min": stats["avg_min"] * factor, "slow_min": stats["slow_min"] * factor}


class _RunCounter:
    """Runs per month for every job, following event triggers back to the scheduled jobs."""

    def __init__(self, schedules: dict[str, dict | list], stats: dict[str, dict | None]):
        self.schedules, self.stats = schedules, stats

    def count(
        self, name: str, new_schedule: dict | None = None, path: tuple[str, ...] = ()
    ) -> float:
        """Runs of a job; with a new schedule, every time trigger upstream runs on it."""
        if name in path:
            raise ValueError(f"event triggers loop: {' -> '.join((*path, name))}")
        schedule = self.schedules[name]
        if _is_always_on(schedule):
            return 0.0
        total, timed = 0.0, []
        for trigger in _get_triggers(schedule):
            event = _get_event(trigger)
            if event is None:
                timed.append(trigger)
                continue
            key, upstream = event
            for up in upstream:
                if up not in self.schedules:
                    raise ValueError(f"job {name!r} follows {up!r}, which is not in jobs")
                up_stats = self.stats[up]
                if up_stats is None:
                    raise ValueError(
                        f"job {name!r} follows always-on job {up!r}, which has no runs"
                    )
                share = up_stats["failed_share"]
                factor = {"on_success_of": 1 - share, "on_failure_of": share}.get(key, 1.0)
                total += self.count(up, new_schedule, (*path, name)) * factor
        if timed:
            if new_schedule:
                total += count_runs_per_month(new_schedule)
            else:
                total += sum(count_runs_per_month(t) for t in timed)
        return total


def _require_number(obj: dict, key: str, what: str) -> float:
    if obj.get(key) is None:
        raise ValueError(f"{what} is missing {key!r}")
    return float(obj[key])


def _price_cost_option(
    option: dict, jobs: dict[str, dict], counter: _RunCounter, rate: float
) -> dict:
    if option.get("unquantified"):
        return {"label": option["label"], "cost_per_month": None, "break_even_slowdown": None}
    name = option.get("job")
    if name not in jobs:
        raise ValueError(f"cost option names job {name!r}, which is not in jobs")
    job = jobs[name]
    schedule, mult = job["schedule"], job["multiplier"]
    changes = [
        key for key in ("schedule", "multiplier", "always_on_hours_per_day") if key in option
    ]
    if len(changes) > 1:
        raise ValueError(
            f"cost option for {name!r} changes {', '.join(changes)}; propose one change per option"
        )
    always_on = _is_always_on(job["schedule"])
    if "schedule" in option and always_on:
        raise ValueError(
            f"cost option for {name!r} sets a schedule, but {name!r} is always on; change its"
            " always_on_hours_per_day"
        )
    if "always_on_hours_per_day" in option and not always_on:
        raise ValueError(f"cost option for {name!r} sets always-on hours, but it is not always on")
    # a smaller instance may run slower; the saving assumes the same run time, so it is an
    # upper bound, and it is gone once the run is old/new multiplier times slower
    break_even = None
    if "schedule" in option:
        schedule = option["schedule"]
        label = (
            f"{name} {describe_schedule(schedule)} instead of {describe_schedule(job['schedule'])}"
        )
    elif "multiplier" in option:
        mult = _require_number(option, "multiplier", f"cost option for {name!r}")
        sizes = f"{option.get('size', '?')} instead of {job.get('size', '?')}"
        label = f"{name} on {sizes} (if it fits)"
        if 0 < mult < job["multiplier"]:
            break_even = job["multiplier"] / mult
    elif "always_on_hours_per_day" in option:
        schedule = {"always_on_hours_per_day": option["always_on_hours_per_day"]}
        label = (
            f"{name} up {_format_number(option['always_on_hours_per_day'])} h/day instead of "
            f"{_format_number(job['schedule']['always_on_hours_per_day'])} h/day"
        )
    else:
        raise ValueError(f"cost option for {name!r} changes nothing the script can price")
    # re-price every job: event-triggered jobs downstream follow the new schedule
    schedules = {**counter.schedules, name: schedule}
    changed = _RunCounter(schedules, counter.stats)
    old_total = sum(j["hours_expected"] for j in jobs.values())
    new_total = 0.0
    for n, j in jobs.items():
        runs, stats = changed.count(n), j["stats"]
        if n == name and _rescales(j, schedule):
            stats = _scale_run_times(stats, j["runs_month"], runs)
        new_total += _compute_hours(
            runs, schedules[n], stats, mult if n == name else j["multiplier"]
        )[0]
    return {
        "label": option.get("label", label),
        "cost_per_month": round((old_total - new_total) * rate, 2),
        "break_even_slowdown": break_even,
    }


def estimate(data: dict) -> dict:
    """All figures for the chat summary and the report."""
    currency = data.get("currency")
    if currency not in CURRENCIES:
        raise ValueError(
            f"currency {currency!r} must be one of {list(CURRENCIES)}; ask whether the workspace"
            " runs in the US (USD) or the EU (EUR)"
        )
    rate = _require_number(data, "rate_per_hour", "the estimate")
    names = [raw.get("name") for raw in data["jobs"]]
    if not all(names):
        raise ValueError("every job needs a 'name'")
    if len(set(names)) != len(names):
        raise ValueError("job names must be unique")
    schedules = {raw["name"]: raw.get("schedule") or {} for raw in data["jobs"]}
    for schedule in schedules.values():
        if not _is_always_on(schedule):
            _get_triggers(schedule)
    stats_by_name = {
        raw["name"]: None if _is_always_on(schedules[raw["name"]]) else compute_run_stats(raw)
        for raw in data["jobs"]
    }
    for raw in data["jobs"]:
        if raw.get("loading", "incremental") not in LOADING:
            raise ValueError(
                f"job {raw['name']!r} has 'loading' {raw['loading']!r}; use 'incremental' or"
                " 'full', or leave it out if the customer doesn't know"
            )
    counter = _RunCounter(schedules, stats_by_name)
    jobs = []
    for raw in data["jobs"]:
        what = f"job {raw.get('name', '?')!r}"
        schedule = schedules[raw["name"]]
        mult = _require_number(raw, "multiplier", what)
        stats = stats_by_name[raw["name"]]
        runs = counter.count(raw["name"])
        expected, high = _compute_hours(runs, schedule, stats, mult)
        jobs.append({
            **raw,
            "schedule": schedule,
            "multiplier": mult,
            "stats": stats,
            "runs_month": runs,
            "label": describe_schedule(schedule),
            "hours_expected": expected,
            "hours_high": high,
            "cost_expected": expected * rate,
            "cost_high": high * rate,
        })

    hours_expected = sum(j["hours_expected"] for j in jobs)
    hours_high = sum(j["hours_high"] for j in jobs)
    runs_total = sum(j["runs_month"] for j in jobs)
    cost_expected = hours_expected * rate
    # always-on jobs have no runs, so their cost would inflate the cost per run
    cost_scheduled = sum(j["cost_expected"] for j in jobs if j["runs_month"])

    by_name = {j["name"]: j for j in jobs}
    what_if = []
    for j in jobs:
        if j["stats"] is None:
            continue
        cells = []
        for _, what_if_schedule in WHAT_IF_SCHEDULES:
            # an event-triggered job follows its upstream jobs to the new schedule
            runs, stats = counter.count(j["name"], what_if_schedule), j["stats"]
            if _rescales(j, what_if_schedule):
                stats = _scale_run_times(stats, j["runs_month"], runs)
            cells.append(_compute_hours(runs, j["schedule"], stats, j["multiplier"])[0] * rate)
        what_if.append({"job": j["name"], "cost": cells})
    engineering = _compare_engineering(data.get("engineering"), cost_expected)

    return {
        "currency": currency,
        "rate": rate,
        "date": data.get("date", ""),
        "title": data.get("title", ""),
        "jobs": jobs,
        "hours_expected": hours_expected,
        "hours_high": hours_high,
        "cost_expected": cost_expected,
        "cost_high": hours_high * rate,
        "runs_per_month": runs_total,
        "cost_per_job": cost_expected / len(jobs) if jobs else 0.0,
        "cost_per_run": cost_scheduled / runs_total if runs_total else None,
        "cost_per_day": cost_expected / DAYS_PER_MONTH,
        "what_if": what_if,
        "savings": [
            _price_cost_option(o, by_name, counter, rate) for o in data.get("cost_options") or []
        ],
        "no_cost_options_reason": (data.get("no_cost_options_reason") or "").strip(),
        "engineering": engineering,
        "assumptions": _list_assumptions(jobs, currency, rate, data.get("notes") or []),
    }


def _compare_engineering(eng: dict | None, cost_expected: float) -> dict | None:
    """dltHub against doing it yourself over the first year: build once, then maintain and
    run servers every month. Parts the customer didn't give stay None ("not given")."""
    if not eng:
        return None
    if "hours_per_month" in eng:
        raise ValueError(
            "engineering: rename 'hours_per_month' to 'maintenance_hours_per_month', and ask"
            " for 'build_hours' (one-off) and 'servers_per_month' too"
        )
    rate = _require_number(eng, "hourly_rate", "engineering")
    build_h, maint_h = eng.get("build_hours"), eng.get("maintenance_hours_per_month")
    if build_h is None and maint_h is None:
        raise ValueError("engineering needs build_hours or maintenance_hours_per_month")
    servers = eng.get("servers_per_month")
    build = None if build_h is None else float(build_h) * rate
    maintain_month = None if maint_h is None else float(maint_h) * rate
    parts_month = [v for v in (maintain_month, servers) if v is not None]
    diy_month_after = float(sum(parts_month)) if parts_month else None
    diy_year = (build or 0.0) + 12 * (diy_month_after or 0.0)
    return {
        "hourly_rate": rate,
        "build_hours": build_h,
        "maintenance_hours_per_month": maint_h,
        "servers_per_month": servers,
        "build": build,
        "maintain_year": None if maintain_month is None else 12 * maintain_month,
        "servers_year": None if servers is None else 12 * float(servers),
        "diy_year": diy_year,
        "diy_month_after": diy_month_after,
        "dlthub_year": 12 * cost_expected,
        "difference": diy_year - 12 * cost_expected,
    }


def _list_engineering_parts(eng: dict, money) -> list[tuple[str, str, str | None]]:
    """The doing-it-yourself breakdown: (part, how it's worked out, amount or None)."""
    rate = money(eng["hourly_rate"])
    build_h, maint_h, servers = (
        eng["build_hours"],
        eng["maintenance_hours_per_month"],
        eng["servers_per_month"],
    )
    return [
        (
            "Build (once)",
            "" if build_h is None else f"{_format_number(build_h)} h × {rate}",
            None if eng["build"] is None else money(eng["build"]),
        ),
        (
            "Maintain",
            "" if maint_h is None else f"{_format_number(maint_h)} h × {rate} × 12",
            None if eng["maintain_year"] is None else money(eng["maintain_year"]),
        ),
        (
            "Servers",
            "" if servers is None else f"{money(float(servers))} × 12",
            None if eng["servers_year"] is None else money(eng["servers_year"]),
        ),
    ]


def _format_engineering_verdict(eng: dict, money) -> str:
    if eng["difference"] > 0:
        return (
            f"dltHub costs {money(eng['difference'])} less in the first year than doing it"
            " yourself."
        )
    return (
        f"In this scenario, doing it yourself is estimated to cost {money(-eng['difference'])}"
        " less in the first year."
    )


def _format_second_year(eng: dict, cost_expected: float, money) -> str:
    if eng["diy_month_after"] is None:
        return ""
    return (
        f"From the second year: dltHub {money(cost_expected)} vs doing it yourself"
        f" {money(eng['diy_month_after'])} per month."
    )


def _list_assumptions(jobs: list[dict], currency: str, rate: float, notes: list[str]) -> list[str]:
    money = _make_money_formatter(currency)
    # every size with each multiplier it was given, in the order the jobs list them
    sizes = list(dict.fromkeys((j.get("size", "?"), j["multiplier"]) for j in jobs))
    lines = [
        f"{money(rate)} per runtime hour;"
        f" {_format_number(DAYS_PER_MONTH)} days per month (365 / 12).",
        "Instance multipliers (from the dltHub docs): "
        + ", ".join(f"{s} {_format_number(m)}×" for s, m in sizes)
        + ".",
    ]
    scheduled = [j for j in jobs if _has_time_trigger(j["schedule"])]
    loading = {
        "incremental": [j["name"] for j in scheduled if j.get("loading") == "incremental"],
        "full": [j["name"] for j in scheduled if j.get("loading") == "full"],
        "incremental (assumed, not known)": [j["name"] for j in scheduled if "loading" not in j],
    }
    if any(loading.values()):
        lines.append(
            "Loading: "
            + "; ".join(f"{kind} — {', '.join(names)}" for kind, names in loading.items() if names)
            + "."
        )
    if any(_rescales(j, j["schedule"]) for j in jobs):
        fixed = round(100 * FIXED_SHARE)
        lines.append(
            f"On another schedule, an incremental run is about {fixed}% start-up time and"
            f" {100 - fixed}% loading new data. Running twice as often halves the new data per"
            f" run, so each run is about {round(100 * (1 - FIXED_SHARE) / 2)}% shorter. Full-load"
            " and event-triggered jobs keep their run time."
        )
    for j in jobs:
        st = j["stats"]
        if st is None:
            lines.append(
                f"{j['name']}: uptime ({_format_number(j['schedule']['always_on_hours_per_day'])}"
                " h/day) is the customer's estimate."
            )
        elif st["never_succeeded"]:
            lines.append(
                f"{j['name']}: all {st['sample']} recent runs failed, billed for the time they ran;"
                " its cost once it works is unknown."
            )
        elif st["assumed"]:
            line = f"{j['name']}: run time is the customer's estimate"
            if st["failed_share"]:
                line += f", and so is its {st['failed_share']:.0%} failure share"
            lines.append(line + ".")
        else:
            line = f"{j['name']}: {st['sample']} recent runs"
            if st["few_runs"]:
                line += " (fewer than 5, so the slow run is the longest one)"
            if st["failed_share"]:
                line += f"; {st['failed_share']:.0%} failed, billed for the time they ran"
            lines.append(line + ".")
    by_name = {j["name"]: j for j in jobs}
    for j in jobs:
        for trigger in [] if _is_always_on(j["schedule"]) else _get_triggers(j["schedule"]):
            event = _get_event(trigger)
            if event is None or event[0] == "on_completion_of":
                continue
            shares = ", ".join(
                f"{up} {by_name[up]['stats']['failed_share']:.0%}" for up in event[1]
            )
            # an upstream with the customer's estimate has no recent runs to take the share from
            assumed = [by_name[up]["stats"]["assumed"] for up in event[1]]
            source = {
                (False,): "their recent runs",
                (True,): "the customer's estimate",
                (False, True): "their recent runs and the customer's estimate",
            }[tuple(sorted(set(assumed)))]
            kind = "fails" if event[0] == "on_failure_of" else "succeeds"
            lines.append(
                f"{j['name']}: runs each time {' or '.join(event[1])} {kind}; failure share"
                f" from {source} ({shares})."
            )
    return lines + list(notes)


def _make_money_formatter(currency: str):
    """A formatter for amounts in the estimate's currency: $1,234 or €1,234.

    Whole units by default, but an amount under 1 keeps its cents (€0.36, not €0).
    """
    symbol = CURRENCIES[currency]

    def format_money(value: float, cents: bool = False) -> str:
        if cents or 0 < abs(value) < 1:
            return f"{symbol}{value:,.2f}"
        return f"{symbol}{value:,.0f}"

    return format_money


def _format_number(value: float) -> str:
    value = float(value)
    return f"{value:,.0f}" if value == int(value) else f"{value:,.1f}"


def _wrap(value: object) -> str:
    """Escape, and let snake_case names break after an underscore instead of mid-word."""
    return _escape(value).replace("_", "_<wbr>")


def _escape(value: object) -> str:
    return html.escape(str(value))


def _format_run_time(j: dict) -> str:
    if j["stats"] is None:
        return f"{_format_number(j['schedule']['always_on_hours_per_day'])} h/day"
    if j["stats"]["never_succeeded"]:
        return f"never succeeded ({_format_number(j['stats']['failed_min'])} min per failed run)"
    return f"{_format_number(j['stats']['avg_min'])} / {_format_number(j['stats']['slow_min'])} min"


def render_summary(est: dict) -> str:
    """Render the estimate as markdown for the chat answer."""
    money = _make_money_formatter(est["currency"])
    out = ["**Assumptions**", *[f"- {a}" for a in est["assumptions"]], ""]
    out += [
        "| Job | Schedule | Runs/month | Average / slow run | Size | Hours/month | "
        f"{CURRENCIES[est['currency']]}/month |",
        "|---|---|---|---|---|---|---|",
    ]
    for j in est["jobs"]:
        runs = "—" if j["stats"] is None else _format_number(j["runs_month"])
        out.append(
            f"| {j['name']} | {j['label']} | {runs} | {_format_run_time(j)} | "
            f"{j.get('size', '?')} ({_format_number(j['multiplier'])}×) | "
            f"{j['hours_expected']:,.1f} | {money(j['cost_expected'], True)} |"
        )
    out.append(
        f"| **Total** | | {_format_number(est['runs_per_month'])} | | | "
        f"**{est['hours_expected']:,.1f}** | **{money(est['cost_expected'], True)}** |"
    )
    out += [
        "",
        f"**Expected about {money(est['cost_expected'], True)} per month; in a heavy month "
        f"up to about {money(est['cost_high'], True)}** (if runs take as long as the "
        "slowest 10%).",
    ]
    if est["what_if"]:
        out += [
            "",
            "**What each job would cost at another schedule**",
            "",
            "| Job | Now | " + " | ".join(n for n, _ in WHAT_IF_SCHEDULES) + " |",
            "|---" * (len(WHAT_IF_SCHEDULES) + 2) + "|",
        ]
        by_name = {j["name"]: j for j in est["jobs"]}
        for row in est["what_if"]:
            job = by_name[row["job"]]
            now = f"{money(job['cost_expected'], True)} ({job['label']})"
            cells = [money(u, True) for u in row["cost"]]
            out.append(f"| {row['job']} | {now} | " + " | ".join(cells) + " |")
    if not est["savings"] and est["no_cost_options_reason"]:
        out += ["", "**Ways to cut cost**", f"- None proposed: {est['no_cost_options_reason']}"]
    if est["savings"]:
        out += ["", "**Ways to cut cost**"]
        for s in est["savings"]:
            if s["cost_per_month"] is None:
                out.append(
                    f"- {s['label']}: saving depends on the new run time — measure after"
                    " the change."
                )
            elif s["break_even_slowdown"]:
                out.append(
                    f"- {s['label']}: saves up to {money(s['cost_per_month'], True)}/month"
                    f" {_format_upper_bound_note(s['break_even_slowdown'])}."
                )
            elif s["cost_per_month"] < 0:  # e.g. more often: more fixed start-up time per month
                out.append(f"- {s['label']}: costs {money(-s['cost_per_month'], True)} more/month.")
            else:
                out.append(f"- {s['label']}: saves {money(s['cost_per_month'], True)}/month.")
    eng = est["engineering"]
    if eng:
        parts = []
        for part, how, amount in _list_engineering_parts(eng, money):
            name = part.split(" ")[0].lower()
            once = " once" if name == "build" else ""
            parts.append(f"{name} {how} = {amount}{once}" if amount else f"{name} not given")
        second = _format_second_year(eng, est["cost_expected"], money)
        out += [
            "",
            f"**dltHub vs. doing it yourself, first year:** dltHub {money(eng['dlthub_year'])}"
            f" (12 × {money(est['cost_expected'])} runtime; build and upkeep included). Doing it"
            f" yourself {money(eng['diy_year'])}: "
            + "; ".join(parts)
            + f". {_format_engineering_verdict(eng, money)}"
            + (f" {second}" if second else ""),
        ]
    return "\n".join(out) + "\n"


def _format_upper_bound_note(slowdown: float) -> str:
    return (
        "if the run time doesn't change; no saving if it runs"
        f" {_format_number(slowdown)}× slower or more"
    )


def _render_bar(label: str, value: str, pct: float, css: str = "") -> str:
    pct = max(0.0, min(100.0, pct))
    return (
        f'<div class="bar"><div class="label"><span>{label}</span><b>{value}</b></div>'
        f'<div class="track"><div class="fill {css}" style="width:{pct:.1f}%"></div></div></div>'
    )


def _render_hidden(hide: bool) -> str:
    """The template's on/off switch for an optional block."""
    return " hidden" if hide else ""


def _render_bar_row(label: str, value: str) -> str:
    """A saving with no bar: unknown until measured, or one that costs more."""
    return f'<div class="bar"><div class="label"><span>{label}</span><b>{value}</b></div></div>'


def _render_saving_bar(label: str, value: str, note: str, saved_pct: float) -> str:
    """Full track = today's bill; split into what is still paid and what the change saves."""
    saved = max(0.0, min(100.0, saved_pct))
    return (
        f'<div class="bar"><div class="label"><span>{label}<br><span class="tag">{note}</span>'
        f"</span><b>{value}</b></div>"
        f'<div class="track split"><div class="fill keep" style="width:{100 - saved:.1f}%"></div>'
        f'<div class="fill saved" style="width:{saved:.1f}%"></div></div></div>'
    )


def render_report(est: dict) -> str:
    """Render the one-page HTML report, escaping every customer-supplied string."""
    money = _make_money_formatter(est["currency"])
    total = est["cost_expected"] or 1.0
    per_run = money(est["cost_per_run"], True) if est["cost_per_run"] is not None else "n/a"
    chips = [
        (money(est["cost_per_job"]), "per job / month"),
        (per_run, "per scheduled run"),
        (money(est["cost_per_day"]), "per day of fresh data"),
        (_format_number(round(est["hours_expected"], 1)), "runtime hours / month"),
    ]
    rows = []
    for j in est["jobs"]:
        if j["stats"] is None or j["stats"]["never_succeeded"]:
            avg = _format_run_time(j)
        else:
            avg = f"{_format_number(j['stats']['avg_min'])} min"
        share = 100 * j["cost_expected"] / total
        rows.append(
            f'<tr><td class="job">{_escape(j["name"])}</td>'
            f'<td class="when">{_wrap(j["label"])}</td>'
            f'<td class="num">{"—" if j["stats"] is None else _format_number(j["runs_month"])}</td>'
            f'<td class="num">{_escape(avg)}</td>'
            f"<td>{_escape(j.get('size', ''))}"
            f' <span class="tag">{_format_number(j["multiplier"])}×</span></td>'
            f'<td class="num">{_format_number(round(j["hours_expected"], 1))}</td>'
            f'<td class="num">{money(j["cost_expected"])}</td>'
            f'<td class="num">{share:.0f}%</td></tr>'
        )

    bars = []
    for s in est["savings"]:
        saving = s["cost_per_month"]
        if saving is None:
            bars.append(_render_bar_row(_escape(s["label"]), "measure after the change"))
        elif saving < 0:
            bars.append(_render_bar_row(_escape(s["label"]), f"+{money(-saving)} / month"))
        else:
            after = max(0.0, est["cost_expected"] - saving)
            note = f"{money(est['cost_expected'])} → {money(after)} per month"
            value = f"−{money(saving)} / month"
            if s["break_even_slowdown"]:
                note += f"; {_format_upper_bound_note(s['break_even_slowdown'])}"
                value = "up to " + value
            bars.append(
                _render_saving_bar(_escape(s["label"]), value, _escape(note), 100 * saving / total)
            )
    reason = est["no_cost_options_reason"] if not est["savings"] else ""

    eng = est["engineering"]
    eng_values = {
        "eng_dlt_bar": "",
        "eng_dlt_year": "",
        "eng_diy_bar": "",
        "eng_diy_rows": "",
        "engineering_verdict": "",
        "eng_second_year": "",
    }
    if eng:
        top = max(eng["diy_year"], eng["dlthub_year"]) or 1.0
        diy_rows = []
        for part, how, amount in _list_engineering_parts(eng, money):
            cell = _escape(amount) if amount else '<span class="tag">not given</span>'
            diy_rows.append(
                f'<tr><td>{part}</td><td>{_escape(how)}</td><td class="num">{cell}</td></tr>'
            )
        eng_values = {
            "eng_dlt_bar": _render_bar(
                "dltHub", f"{money(eng['dlthub_year'])}", 100 * eng["dlthub_year"] / top, "dlt"
            ),
            "eng_dlt_year": money(eng["dlthub_year"]),
            "eng_diy_bar": _render_bar(
                "Doing it yourself", money(eng["diy_year"]), 100 * eng["diy_year"] / top, "diy"
            ),
            "eng_diy_rows": "".join(diy_rows),
            "engineering_verdict": _format_engineering_verdict(eng, money),
            "eng_second_year": _format_second_year(eng, est["cost_expected"], money),
        }

    title = f" · {_escape(est['title'])}" if est["title"] else ""
    values = {
        "title_line": f"Prepared {_escape(est['date'])}{title}",
        "cost_expected": money(est["cost_expected"]),
        "cost_high": money(est["cost_high"]),
        "chips": "".join(f'<div class="chip"><b>{v}</b><span>{k}</span></div>' for v, k in chips),
        "rate_line": f"1 credit = 1 runtime hour. You pay {money(est['rate'])} per runtime hour,"
        " times the instance size multiplier, only while a job runs. No minimum, no long-term"
        " contract.",
        "job_rows": "".join(rows),
        "runs_total": _format_number(est["runs_per_month"]),
        "hours_expected": _format_number(round(est["hours_expected"], 1)),
        "savings_hidden": _render_hidden(not est["savings"] and not reason),
        "options_hidden": _render_hidden(not est["savings"]),
        "reason_hidden": _render_hidden(not reason),
        "no_cost_options_reason": _escape(reason),
        "savings_bars": "".join(bars),
        "engineering_hidden": _render_hidden(not eng),
        "next_step_hidden": _render_hidden(est["hours_expected"] < STEADY_USAGE_HOURS),
        **eng_values,
        "assumption_items": "".join(f"<li>{_escape(a)}</li>" for a in est["assumptions"]),
        "date": _escape(est["date"]),
    }
    return Template(TEMPLATE.read_text(encoding="utf-8")).substitute(values)


def check_cost_options(data: dict) -> None:
    """Refuse an estimate without cost options, or with none and no reason given."""
    if "cost_options" not in data:
        raise ValueError(
            "cost_options is missing: choose the changes to propose (SKILL.md Step 4). If none"
            ' fits, pass "cost_options": [] and say why in "no_cost_options_reason".'
        )
    if not data["cost_options"] and not (data.get("no_cost_options_reason") or "").strip():
        raise ValueError(
            'cost_options is empty: say why in "no_cost_options_reason" (for example, every'
            " job already runs daily on the smallest instance); the report shows it to the user."
        )


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    s = sub.add_parser("summary", help="print the estimate as markdown for the chat answer")
    s.add_argument("estimate", help="estimate JSON file")
    r = sub.add_parser("report", help="write the one-page HTML report")
    r.add_argument("estimate", help="estimate JSON file")
    r.add_argument("--out", default="reports/payg-cost-estimate.html", help="HTML file to write")
    args = parser.parse_args(argv)

    data = json.loads(Path(args.estimate).read_text(encoding="utf-8"))
    check_cost_options(data)
    est = estimate(data)
    money = _make_money_formatter(est["currency"])
    if args.command == "summary":
        sys.stdout.write(render_summary(est))
        return
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render_report(est), encoding="utf-8")
    sys.stdout.write(
        f"Wrote {out}: about {money(est['cost_expected'], True)}/month, up to "
        f"{money(est['cost_high'], True)} in a heavy month\n"
    )


if __name__ == "__main__":
    main()
