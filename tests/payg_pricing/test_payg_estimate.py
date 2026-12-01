"""Tests for `payg_estimate.py`, which computes the PAYG cost estimate."""

import importlib.util
import json
from pathlib import Path

import pytest

from tests.utils import REPO_ROOT

SKILL_DIR = REPO_ROOT / "workbench/payg-pricing/skills/pricing-estimation"
_spec = importlib.util.spec_from_file_location("payg_estimate", SKILL_DIR / "payg_estimate.py")
assert _spec and _spec.loader
pe = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(pe)


def make_schedule(n: int, unit: str = "minutes") -> dict:
    return {"every": n, "unit": unit}


def make_assumed(avg: float, slow: float) -> dict:
    return {"avg_minutes": avg, "slow_minutes": slow}


def make_worked_example() -> dict:
    """The worked example from SKILL.md: 3 jobs, durations given as customer assumptions."""
    # warehouse_daily reads everything on each run; the other two only new data
    return {
        "currency": "USD",
        "rate_per_hour": 10,
        "date": "2026-11-11",
        "jobs": [
            {
                "name": "orders_sync",
                "loading": "incremental",
                "schedule": make_schedule(15),
                "size": "small",
                "multiplier": 1,
                "assumed": make_assumed(2, 3),
            },
            {
                "name": "crm_hourly",
                "loading": "incremental",
                "schedule": make_schedule(1, "hours"),
                "size": "medium",
                "multiplier": 2,
                "assumed": make_assumed(5, 8),
            },
            {
                "name": "warehouse_daily",
                "loading": "full",
                "schedule": make_schedule(1, "days"),
                "size": "small",
                "multiplier": 1,
                "assumed": make_assumed(20, 30),
            },
        ],
        "cost_options": [
            {"job": "orders_sync", "schedule": make_schedule(30)},
            {"job": "crm_hourly", "schedule": make_schedule(2, "hours")},
            {"job": "crm_hourly", "size": "small", "multiplier": 1},
            {"label": "Incremental loading for warehouse_daily", "unquantified": True},
        ],
    }


@pytest.mark.parametrize(
    "schedule, runs",
    [
        # an average month is 365 / 12 days
        (make_schedule(5), 8760),
        (make_schedule(15), 2920),
        (make_schedule(30), 1460),
        (make_schedule(1, "hours"), 730),
        (make_schedule(6, "hours"), 365 / 3),
        (make_schedule(1, "days"), 365 / 12),
        ({"cron": "*/15 * * * *"}, 2920),
        ({"cron": "0 * * * *"}, 730),
        ({"cron": "0 2 * * *"}, 365 / 12),  # same as every 1 day
        ({"cron": "0 9 * * 1-5"}, 261 / 12),  # weekdays only: not 30
        ({"cron": "0 9 * * MON-FRI"}, 261 / 12),  # names work too
        ({"cron": "0 9 * * 1"}, 52 / 12),  # weekly on Mondays
        ({"cron": "30 8,17 * * *"}, 2 * 365 / 12),
        ({"cron": "0 2 4 * *"}, 1),  # monthly on the 4th
        ({"cron": "0 0 1 7 *"}, 1 / 12),  # yearly, in July
        ({"cron": "0 2 L * *"}, 1),  # last day of the month
    ],
    ids=[
        "every-5-min",
        "every-15-min",
        "every-30-min",
        "hourly",
        "every-6-h",
        "daily",
        "cron-every-15-min",
        "cron-hourly",
        "cron-daily",
        "cron-weekdays",
        "cron-weekday-names",
        "cron-weekly",
        "cron-twice-a-day",
        "cron-monthly",
        "cron-yearly",
        "cron-last-day-of-month",
    ],
)
def test_runs_per_month(schedule: dict, runs: float) -> None:
    assert pe.count_runs_per_month(schedule) == pytest.approx(runs)


@pytest.mark.parametrize(
    "cron, label",
    [
        ("0 */6 * * *", "4× a day"),
        ("0 2 * * *", "daily"),
        ("0 * * * *", "hourly"),
        ("0 9 * * 1-5", "21.8× a month"),
        ("0 9 * * 1", "4.3× a month"),
        ("0 2 4 * *", "1× a month"),
        ("0 0 1 7 *", "1× a year"),
    ],
    ids=["four-a-day", "daily", "hourly", "weekdays", "weekly", "monthly", "yearly"],
)
def test_cron_labels_are_readable(cron: str, label: str) -> None:
    assert pe.describe_schedule({"cron": cron}) == label


def test_bad_schedule_fails_loudly() -> None:
    with pytest.raises(ValueError, match="schedule"):
        pe.count_runs_per_month({"every": 15, "unit": "fortnights"})


def test_run_stats_from_raw_runs() -> None:
    runs = [{"minutes": m, "status": "ok"} for m in (1, 2, 3, 4, 5, 6, 7, 8, 9, 10)]
    runs += [{"minutes": 0.5, "status": "failed"}, {"minutes": 1.5, "status": "failed"}]
    stats = pe.compute_run_stats({"name": "j", "runs": runs})

    assert stats["avg_min"] == 5.5
    assert stats["slow_min"] == 9  # 90th percentile, nearest rank
    assert stats["failed_share"] == 2 / 12
    assert stats["failed_min"] == 1.0
    assert stats["sample"] == 12


def test_few_runs_use_the_longest_as_slow() -> None:
    runs = [{"minutes": m, "status": "ok"} for m in (2, 3, 7)]
    stats = pe.compute_run_stats({"name": "j", "runs": runs})

    assert stats["slow_min"] == 7
    assert stats["few_runs"] is True


def test_job_without_runs_or_assumption_fails() -> None:
    with pytest.raises(ValueError, match="no runs"):
        pe.compute_run_stats({"name": "j", "runs": []})


def test_job_that_never_succeeded_is_billed_for_its_failed_runs() -> None:
    stats = pe.compute_run_stats({"name": "j", "runs": [{"minutes": 0.2, "status": "failed"}] * 4})

    assert stats["never_succeeded"] is True
    assert stats["failed_share"] == 1
    assert stats["failed_min"] == pytest.approx(0.2)


DAILY_RUNS = 365 / 12


def make_job(name: str, schedule: dict | list, runs: list[dict] | None = None) -> dict:
    return {
        "name": name,
        "schedule": schedule,
        "loading": "incremental",
        "size": "small",
        "multiplier": 1,
        "runs": runs or [{"minutes": 1, "status": "ok"}],
    }


def make_runs(failed: int, ok: int, failed_min: float = 0.5, ok_min: float = 1) -> list[dict]:
    return [{"minutes": failed_min, "status": "failed"}] * failed + [
        {"minutes": ok_min, "status": "ok"}
    ] * ok


def make_failing_loads_example() -> dict:
    """An inspector agent that runs each time either of two daily loads fails."""
    return {
        "currency": "USD",
        "rate_per_hour": 10,
        "jobs": [
            make_job("business_partner", make_schedule(1, "days"), make_runs(failed=3, ok=7)),
            make_job(
                "bp_address", make_schedule(1, "days"), make_runs(failed=4, ok=0, failed_min=0.2)
            ),
            make_job(
                "job_inspector",
                {"on_failure_of": ["business_partner", "bp_address"]},
                [{"minutes": 0.7, "status": "ok"}],
            ),
        ],
    }


def count_runs_by_job(est: dict) -> dict[str, float]:
    return {j["name"]: j["runs_month"] for j in est["jobs"]}


def test_on_failure_of_runs_once_per_upstream_failure() -> None:
    runs = count_runs_by_job(pe.estimate(make_failing_loads_example()))

    # 30% of business_partner's runs fail and all of bp_address's: not 2 x the daily runs
    assert runs["job_inspector"] == pytest.approx(DAILY_RUNS * (0.3 + 1.0))


@pytest.mark.parametrize(
    "event, share",
    [("on_success_of", 0.7), ("on_failure_of", 0.3), ("on_completion_of", 1.0)],
    ids=["on-success", "on-failure", "on-completion"],
)
def test_each_event_trigger_follows_its_share(event: str, share: float) -> None:
    data = {
        "currency": "USD",
        "rate_per_hour": 10,
        "jobs": [
            make_job("load", make_schedule(1, "hours"), make_runs(failed=3, ok=7)),
            make_job("after", {event: "load"}),
        ],
    }

    assert count_runs_by_job(pe.estimate(data))["after"] == pytest.approx(730 * share)


def test_event_triggers_chain() -> None:
    data = {
        "currency": "USD",
        "rate_per_hour": 10,
        "jobs": [
            make_job("ingest", make_schedule(1, "days"), make_runs(failed=1, ok=9)),
            make_job("transform", {"on_success_of": "ingest"}, make_runs(failed=1, ok=1)),
            make_job("report", {"on_completion_of": "transform"}),
        ],
    }
    runs = count_runs_by_job(pe.estimate(data))

    assert runs["transform"] == pytest.approx(DAILY_RUNS * 0.9)
    assert runs["report"] == pytest.approx(DAILY_RUNS * 0.9)


def test_a_list_of_triggers_adds_up() -> None:
    data = {
        "currency": "USD",
        "rate_per_hour": 10,
        "jobs": [
            make_job("backfill", make_schedule(1, "days")),
            make_job("daily_load", [{"cron": "0 8 * * *"}, {"on_success_of": "backfill"}]),
        ],
    }
    est = pe.estimate(data)

    assert count_runs_by_job(est)["daily_load"] == pytest.approx(2 * DAILY_RUNS)
    assert est["jobs"][1]["label"] == "daily + when backfill succeeds"


def test_event_labels() -> None:
    assert pe.describe_schedule({"on_failure_of": ["a", "b"]}) == "when a or b fails"
    assert pe.describe_schedule({"on_success_of": "a"}) == "when a succeeds"
    assert pe.describe_schedule({"on_completion_of": "a"}) == "when a finishes"


def test_assumed_upstream_can_give_a_failure_share() -> None:
    data = {
        "currency": "USD",
        "rate_per_hour": 10,
        "jobs": [
            {
                "name": "load",
                "loading": "incremental",
                "schedule": make_schedule(1, "days"),
                "size": "small",
                "multiplier": 1,
                "assumed": {"avg_minutes": 5, "failed_share": 0.1},
            },
            make_job("inspector", {"on_failure_of": "load"}),
        ],
    }
    est = pe.estimate(data)

    assert count_runs_by_job(est)["inspector"] == pytest.approx(DAILY_RUNS * 0.1)
    assert "and so is its 10% failure share" in " ".join(est["assumptions"])
    assert (
        "inspector: runs each time load fails; failure share from the customer's estimate"
        " (load 10%)." in est["assumptions"]
    )


@pytest.mark.parametrize(
    "jobs, error",
    [
        ([make_job("a", {"on_failure_of": "nope"})], "not in jobs"),
        ([make_job("a", {"on_success_of": "b"}), make_job("b", {"on_success_of": "a"})], "loop"),
        ([make_job("a", {"on_failure_of": "a"})], "loop"),
        (
            [
                {**make_job("dash", {"always_on_hours_per_day": 8}), "runs": None},
                make_job("a", {"on_failure_of": "dash"}),
            ],
            "always-on",
        ),
        ([make_job("a", {"on_failure_of": []})], "no upstream"),
        (
            [make_job("a", make_schedule(1, "days")), make_job("a", make_schedule(1, "days"))],
            "unique",
        ),
    ],
    ids=[
        "unknown-upstream",
        "two-job-loop",
        "follows-itself",
        "follows-always-on",
        "no-upstream",
        "duplicate-name",
    ],
)
def test_bad_event_triggers_fail_loudly(jobs: list[dict], error: str) -> None:
    with pytest.raises(ValueError, match=error):
        pe.estimate({"currency": "USD", "rate_per_hour": 10, "jobs": jobs})


@pytest.mark.parametrize(
    "jobs, error",
    [
        ([{**make_job("a", make_schedule(1, "days")), "name": None}], "needs a 'name'"),
        ([make_job("a", make_schedule(0, "hours"))], "positive 'every'"),
        ([make_job("a", make_schedule(-15))], "positive 'every'"),
        (
            [{**make_job("dash", [{"always_on_hours_per_day": 8}]), "runs": None}],
            "schedule of its own",
        ),
    ],
    ids=["missing-name", "every-zero", "every-negative", "always-on-in-a-trigger-list"],
)
def test_bad_jobs_fail_loudly(jobs: list[dict], error: str) -> None:
    with pytest.raises(ValueError, match=error):
        pe.estimate({"currency": "USD", "rate_per_hour": 10, "jobs": jobs})


def test_runs_per_month_refuses_event_triggers() -> None:
    with pytest.raises(ValueError, match="other jobs"):
        pe.count_runs_per_month({"on_failure_of": "a"})


def test_job_that_never_succeeded_in_the_estimate() -> None:
    est = pe.estimate(make_failing_loads_example())
    bp = {j["name"]: j for j in est["jobs"]}["bp_address"]

    assert bp["hours_expected"] == pytest.approx(DAILY_RUNS * 0.2 / 60)
    md = pe.render_summary(est)
    assert "never succeeded (0.2 min per failed run)" in md
    assert "bp_address: all 4 recent runs failed" in md
    assert "its cost once it works is unknown" in md
    assert (
        "job_inspector: runs each time business_partner or bp_address fails; failure share"
        " from their recent runs (business_partner 30%, bp_address 100%)." in md
    )


def test_report_shows_never_succeeded_and_event_label() -> None:
    page = pe.render_report(pe.estimate(make_failing_loads_example()))

    assert "never succeeded (0.2 min per failed run)</td>" in page
    assert "min per failed run) min" not in page
    assert "when business_<wbr>partner or bp_<wbr>address fails" in page
    assert '<td class="num">1 min</td>' in page


def test_what_if_table_moves_event_jobs_with_their_upstream() -> None:
    est = pe.estimate(make_failing_loads_example())
    what_if = {row["job"]: row["cost"] for row in est["what_if"]}
    hourly = [label for label, _ in pe.WHAT_IF_SCHEDULES].index("Hourly")

    # both loads hourly: the inspector runs 730 x (30% + 100%) times, 0.7 min each, $10/h
    assert what_if["job_inspector"][hourly] == pytest.approx(730 * 1.3 * 0.7 / 60 * 10)


def test_worked_example_totals() -> None:
    est = pe.estimate(make_worked_example())

    assert [round(j["hours_expected"], 1) for j in est["jobs"]] == [97.3, 121.7, 10.1]
    assert round(est["cost_expected"], 2) == 2291.39
    assert round(est["cost_high"], 2) == 3558.75
    assert est["runs_per_month"] == pytest.approx(2920 + 730 + 365 / 12)


def test_failed_runs_are_billed_once() -> None:
    runs = [{"minutes": 6, "status": "ok"}] * 9 + [{"minutes": 3, "status": "failed"}]
    data = {
        "currency": "USD",
        "rate_per_hour": 10,
        "jobs": [
            {
                "name": "flaky",
                "loading": "incremental",
                "schedule": make_schedule(1, "days"),
                "size": "small",
                "multiplier": 1,
                "runs": runs,
            }
        ],
    }
    est = pe.estimate(data)

    # 365 / 12 runs, 10% failed: 0.9 x 6 min + 0.1 x 3 min = 5.7 min per run
    assert est["hours_expected"] == pytest.approx(365 / 12 * 5.7 / 60)


def test_always_on_job() -> None:
    data = {
        "currency": "USD",
        "rate_per_hour": 10,
        "jobs": [
            {
                "name": "dash",
                "schedule": {"always_on_hours_per_day": 8},
                "size": "medium",
                "multiplier": 2,
            }
        ],
    }
    est = pe.estimate(data)

    assert est["hours_expected"] == est["hours_high"] == pytest.approx(8 * 2 * 365 / 12)
    assert est["cost_per_run"] is None


def test_cost_per_run_leaves_always_on_jobs_out() -> None:
    data = make_worked_example()
    data["jobs"].append({
        "name": "dash",
        "schedule": {"always_on_hours_per_day": 10},
        "size": "small",
        "multiplier": 1,
    })
    est = pe.estimate(data)

    assert round(est["cost_expected"], 2) == 5333.06
    assert est["cost_per_run"] == pytest.approx(2291.39 / 3680.42, abs=1e-4)


def test_what_if_table() -> None:
    est = pe.estimate(make_worked_example())
    what_if = {row["job"]: row["cost"] for row in est["what_if"]}

    # an incremental run is 20% fixed plus 80% that grows with the time since the last run:
    # orders_sync (2,920 runs of 2 min) at r runs a month costs (0.4 r + 4,672) / 6
    assert [round(v, 2) for v in what_if["orders_sync"]] == [973.33, 827.33, 786.78, 780.69]
    assert [round(v, 2) for v in what_if["crm_hourly"]] == [1946.67, 1216.67, 1013.89, 983.47]
    # a full load reads everything on each run: its run time doesn't change
    assert [round(v, 2) for v in what_if["warehouse_daily"]] == [9733.33, 2433.33, 405.56, 101.39]


def test_what_if_table_rescales_an_incremental_daily_job() -> None:
    data = make_worked_example()
    data["jobs"][2]["loading"] = "incremental"
    what_if = {row["job"]: row["cost"] for row in pe.estimate(data)["what_if"]}

    assert [round(v, 2) for v in what_if["warehouse_daily"]] == [2027.78, 567.78, 162.22, 101.39]


def test_unknown_loading_is_treated_as_incremental() -> None:
    data = make_worked_example()
    del data["jobs"][0]["loading"]
    est = pe.estimate(data)
    what_if = {row["job"]: row["cost"] for row in est["what_if"]}

    assert [round(v, 2) for v in what_if["orders_sync"]] == [973.33, 827.33, 786.78, 780.69]
    assert (
        "Loading: incremental — crm_hourly; full — warehouse_daily;"
        " incremental (assumed, not known) — orders_sync." in est["assumptions"]
    )


@pytest.mark.parametrize("loading", ["replace", "merge"], ids=["replace", "merge"])
def test_loading_is_incremental_or_full(loading: str) -> None:
    data = make_worked_example()
    data["jobs"][0]["loading"] = loading
    with pytest.raises(ValueError, match="'incremental' or 'full'"):
        pe.estimate(data)


def test_twice_as_often_makes_each_run_40_percent_shorter() -> None:
    # hourly at 20 min; every 30 min: twice the runs at 12 min each
    data = {
        "currency": "USD",
        "rate_per_hour": 10,
        "jobs": [
            make_job("sync", make_schedule(1, "hours"), [{"minutes": 20, "status": "ok"}] * 5)
        ],
        "cost_options": [{"job": "sync", "schedule": make_schedule(30)}],
    }
    est = pe.estimate(data)

    assert est["cost_expected"] == pytest.approx(730 * 20 / 60 * 10)
    assert est["savings"][0]["cost_per_month"] == round(-(1460 * 12 - 730 * 20) / 60 * 10, 2)
    md = pe.render_summary(est)
    assert "Running twice as often halves the new data per run, so each run is about 40%" in md
    assert "Loading: incremental — sync." in md
    assert "sync every 30 min instead of hourly: costs $486.67 more/month." in md
    assert "+$487 / month" in pe.render_report(est)


def test_cost_options_are_priced_by_the_script() -> None:
    est = pe.estimate(make_worked_example())
    savings = [(s["label"], s["cost_per_month"]) for s in est["savings"]]

    assert savings[0] == ("orders_sync every 30 min instead of every 15 min", 97.33)
    assert savings[1] == ("crm_hourly every 2 h instead of hourly", 121.67)
    assert savings[2] == ("crm_hourly on small instead of medium (if it fits)", 608.33)
    assert savings[3] == ("Incremental loading for warehouse_daily", None)


def test_cadence_option_on_an_upstream_saves_on_its_event_jobs_too() -> None:
    # a daily load that fails 40% of the time, an inspector on failure, a dq check on success
    def pipeline(load_schedule: dict, ok_min: float = 10) -> dict:
        return {
            "currency": "USD",
            "rate_per_hour": 10,
            "jobs": [
                make_job(
                    "load", load_schedule, make_runs(failed=4, ok=6, failed_min=5, ok_min=ok_min)
                ),
                make_job(
                    "inspector", {"on_failure_of": ["load"]}, [{"minutes": 3, "status": "ok"}]
                ),
                make_job("dq", {"on_success_of": ["load"]}, [{"minutes": 4, "status": "ok"}]),
            ],
            "cost_options": [{"job": "load", "schedule": make_schedule(2, "days")}],
        }

    est = pe.estimate(pipeline(make_schedule(1, "days")))
    # every 2 days, an incremental load takes 0.2 + 0.8 x 2 = 1.8 times as long
    after = pe.estimate(pipeline(make_schedule(2, "days"), ok_min=18))["cost_expected"]

    # the saving is what the whole estimate drops by, not only the load's own share
    assert est["savings"][0]["cost_per_month"] == round(est["cost_expected"] - after, 2)


def test_size_option_is_an_upper_bound_with_break_even() -> None:
    est = pe.estimate(make_worked_example())
    slowdown = [s["break_even_slowdown"] for s in est["savings"]]

    # a smaller instance may run slower; medium 2x -> small 1x saves nothing at 2x slower
    assert slowdown == [None, None, 2, None]


def test_size_option_to_a_bigger_instance_has_no_break_even() -> None:
    data = make_worked_example()
    data["cost_options"] = [{"job": "orders_sync", "size": "medium", "multiplier": 2}]
    est = pe.estimate(data)

    assert est["savings"][0]["break_even_slowdown"] is None


def test_cost_option_for_unknown_job_fails() -> None:
    data = make_worked_example()
    data["cost_options"] = [{"job": "nope", "schedule": make_schedule(30)}]

    with pytest.raises(ValueError, match="nope"):
        pe.estimate(data)


DASHBOARD = {
    "name": "dashboard",
    "schedule": {"always_on_hours_per_day": 8},
    "size": "small",
    "multiplier": 1,
}


@pytest.mark.parametrize(
    "option, error",
    [
        (
            {"job": "crm_hourly", "schedule": make_schedule(2, "hours"), "multiplier": 1},
            "one change per option",
        ),
        ({"job": "crm_hourly", "always_on_hours_per_day": 4}, "it is not always on"),
        ({"job": "dashboard", "schedule": make_schedule(1, "hours")}, "is always on"),
    ],
    ids=["two-changes", "uptime-of-a-scheduled-job", "schedule-of-an-always-on-job"],
)
def test_bad_cost_options_fail_loudly(option: dict, error: str) -> None:
    data = make_worked_example()
    data["jobs"].append(dict(DASHBOARD))
    data["cost_options"] = [option]

    with pytest.raises(ValueError, match=error):
        pe.estimate(data)


ENGINEERING = {
    "build_hours": 80,
    "maintenance_hours_per_month": 2,
    "hourly_rate": 90,
    "servers_per_month": 90,
}


def test_engineering_compares_the_first_year() -> None:
    data = make_worked_example()
    data["engineering"] = dict(ENGINEERING)
    eng = pe.estimate(data)["engineering"]

    assert eng["build"] == 7200  # 80 h x 90, once
    assert eng["maintain_year"] == 2160  # 2 h x 90 x 12
    assert eng["servers_year"] == 1080  # 90 x 12
    assert eng["diy_year"] == 10440
    assert eng["dlthub_year"] == pytest.approx(12 * pe.estimate(data)["cost_expected"])
    assert eng["difference"] == pytest.approx(eng["diy_year"] - eng["dlthub_year"])
    assert eng["diy_month_after"] == 270  # maintain + servers, from the second year


def test_engineering_parts_can_be_skipped() -> None:
    data = make_worked_example()
    data["engineering"] = {"maintenance_hours_per_month": 2, "hourly_rate": 90}
    eng = pe.estimate(data)["engineering"]

    assert eng["build"] is None and eng["servers_year"] is None
    assert eng["diy_year"] == 2160


@pytest.mark.parametrize(
    "engineering, error",
    [
        ({"build_hours": 80}, "hourly_rate"),
        ({"hourly_rate": 90, "servers_per_month": 50}, "build_hours or maintenance"),
        ({"hours_per_month": 40, "hourly_rate": 100}, "maintenance_hours_per_month"),
    ],
    ids=["no-rate", "no-hours", "old-field-name"],
)
def test_bad_engineering_fails_loudly(engineering: dict, error: str) -> None:
    data = make_worked_example()
    data["engineering"] = engineering

    with pytest.raises(ValueError, match=error):
        pe.estimate(data)


def test_report_shows_the_first_year_breakdown() -> None:
    data = make_worked_example()
    data["currency"] = "EUR"
    data["cost_options"] = []
    data["no_cost_options_reason"] = "None."
    data["jobs"] = data["jobs"][2:]  # warehouse_daily only: about €101 / month
    data["engineering"] = dict(ENGINEERING)
    page = pe.render_report(pe.estimate(data))

    assert "<h2>dltHub vs. doing it yourself: first year</h2>" in page
    assert "80 h × €90" in page and "€7,200" in page
    assert "2 h × €90 × 12" in page and "€2,160" in page
    assert "€90 × 12" in page and "€1,080" in page
    assert "dltHub costs €9,223 less in the first year than doing it yourself." in page
    assert "From the second year: dltHub €101 vs doing it yourself €270 per month." in page


def test_report_marks_skipped_engineering_parts_and_flips_the_verdict() -> None:
    data = make_worked_example()  # about $2,291 / month: more than doing it yourself
    data["engineering"] = {"maintenance_hours_per_month": 2, "hourly_rate": 90}
    page = pe.render_report(pe.estimate(data))

    assert page.count("not given") == 2  # build and servers
    assert "doing it yourself is estimated to cost $25,337 less in the first year" in page


def test_assumptions_list_each_multiplier_of_a_size() -> None:
    data = make_worked_example()
    data["jobs"][1]["size"] = "small"  # crm_hourly keeps its 2x multiplier

    assert (
        "Instance multipliers (from the dltHub docs): small 1×, small 2×."
        in pe.estimate(data)["assumptions"]
    )


def test_assumptions_are_generated() -> None:
    runs = [{"minutes": 2, "status": "ok"}] * 3
    data = make_worked_example()
    data["jobs"][0] = {
        "name": "orders_sync",
        "schedule": make_schedule(15),
        "loading": "incremental",
        "size": "small",
        "multiplier": 1,
        "runs": runs,
    }
    est = pe.estimate(data)
    text = " ".join(est["assumptions"])

    assert "Loading: incremental — orders_sync, crm_hourly; full — warehouse_daily." in text

    assert "30.4 days per month (365 / 12)" in text
    assert "orders_sync: 3 recent runs" in text and "fewer than 5" in text
    assert "crm_hourly: run time is the customer's estimate" in text
    assert "small 1×" in text and "medium 2×" in text


def test_summary_markdown() -> None:
    md = pe.render_summary(pe.estimate(make_worked_example()))

    assert "| orders_sync | every 15 min | 2,920 |" in md
    assert "Expected about $2,291.39 per month" in md
    assert "up to about $3,558.75" in md
    # the what-if table names today's cost in its own column instead of bold formatting
    assert "| Job | Now | Every 15 min | Hourly | Every 6 h | Daily |" in md
    assert "| orders_sync | $973.33 (every 15 min) | $973.33 | $827.33 |" in md
    assert "| warehouse_daily | $101.39 (daily) |" in md
    assert "in bold" not in md and "**$973.33**" not in md
    assert "saves $97.33/month" in md
    assert (
        "crm_hourly on small instead of medium (if it fits): saves up to $608.33/month if the"
        " run time doesn't change; no saving if it runs 2× slower or more." in md
    )
    assert "measure after the change" in md


def test_eur_workspace_is_priced_in_euros() -> None:
    data = make_worked_example()
    data["currency"] = "EUR"
    data["engineering"] = dict(ENGINEERING)
    est = pe.estimate(data)
    md = pe.render_summary(est)
    page = pe.render_report(est)

    # same rate, same numbers: only the currency changes
    assert "€10 per runtime hour" in md
    assert "| Hours/month | €/month |" in md
    assert "Expected about €2,291.39 per month" in md
    assert "saves €97.33/month" in md
    assert "build 80 h × €90 = €7,200 once; maintain 2 h × €90 × 12 = €2,160" in md
    assert "$" not in md
    assert "About €2,291 per month" in page and "You pay €10 per runtime hour" in page
    assert "up to −€608 / month" in page


@pytest.mark.parametrize(
    "currency", [None, "GBP", "usd"], ids=["missing", "other-currency", "lower-case"]
)
def test_currency_must_be_usd_or_eur(currency: str | None) -> None:
    data = make_worked_example()
    data["currency"] = currency
    with pytest.raises(ValueError, match="US \\(USD\\) or the EU \\(EUR\\)"):
        pe.estimate(data)


def test_report_is_self_contained_and_escaped() -> None:
    data = make_worked_example()
    data["jobs"][0]["name"] = "<b>orders</b>"
    data["cost_options"][0]["job"] = "<b>orders</b>"
    data["engineering"] = dict(ENGINEERING)
    page = pe.render_report(pe.estimate(data))

    assert page.startswith("<!doctype html>")
    assert "<script" not in page.lower()
    assert "http://" not in page and "https://" not in page
    assert "<b>orders</b>" not in page and "&lt;b&gt;orders&lt;/b&gt;" in page
    assert "$2,291" in page and "doing it yourself: first year" in page
    assert "$cost" not in page and "$job_rows" not in page


def test_report_without_engineering_hides_the_section() -> None:
    page = pe.render_report(pe.estimate(make_worked_example()))

    assert "<section hidden>\n    <h2>dltHub vs. doing it yourself: first year</h2>" in page


def test_report_with_cost_options_hides_the_reason() -> None:
    page = pe.render_report(pe.estimate(make_worked_example()))

    assert "<section>\n    <h2>Ways to lower it</h2>" in page
    assert '<p class="legend" hidden>No changes to propose' in page


def test_report_marks_size_saving_as_upper_bound() -> None:
    page = pe.render_report(pe.estimate(make_worked_example()))

    assert "up to −$608 / month" in page
    assert "if the run time doesn&#x27;t change; no saving if it runs 2× slower or more" in page


def test_cli(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    src = tmp_path / "estimate.json"
    out = tmp_path / "report.html"
    src.write_text(json.dumps(make_worked_example()), encoding="utf-8")

    pe.main(["summary", str(src)])
    assert "Expected about $2,291.39" in capsys.readouterr().out

    pe.main(["report", str(src), "--out", str(out)])
    assert out.read_text(encoding="utf-8").startswith("<!doctype html>")


def test_money_keeps_cents_under_one_unit() -> None:
    money = pe._make_money_formatter("EUR")
    assert money(0.36) == "€0.36"
    assert money(10.88) == "€11"
    assert money(10.88, True) == "€10.88"
    assert money(0) == "€0"


def test_missing_cost_options_are_refused() -> None:
    data = make_worked_example()
    del data["cost_options"]

    with pytest.raises(ValueError, match="cost_options is missing"):
        pe.check_cost_options(data)


def test_empty_cost_options_need_a_reason() -> None:
    data = make_worked_example()
    data["cost_options"] = []

    with pytest.raises(ValueError, match="no_cost_options_reason"):
        pe.check_cost_options(data)


def test_reason_for_no_cost_options_is_shown_to_the_user() -> None:
    data = make_worked_example()
    data["cost_options"] = []
    data["no_cost_options_reason"] = "Every job already runs daily on the <small> instance."
    pe.check_cost_options(data)
    est = pe.estimate(data)

    assert "- None proposed: Every job already runs daily" in pe.render_summary(est)
    page = pe.render_report(est)
    assert "Ways to lower it" in page
    reason = "Every job already runs daily on the &lt;small&gt; instance."
    assert f"No changes to propose: {reason}" in page


def test_report_example_is_up_to_date() -> None:
    """report-example.html previews the template with mock data; it must match the code."""
    data = json.loads((SKILL_DIR / "report-example.json").read_text(encoding="utf-8"))
    pe.check_cost_options(data)
    expected = pe.render_report(pe.estimate(data))

    assert (SKILL_DIR / "report-example.html").read_text(encoding="utf-8") == expected, (
        "report-example.html is stale; regenerate it from the skill folder: uv run python"
        " payg_estimate.py report report-example.json --out report-example.html"
    )


def test_next_step_shows_only_at_steady_usage() -> None:
    """At or above STEADY_USAGE_HOURS the report points to an annual plan; below, it doesn't."""
    marker = "<section hidden>\n    <h2>Next step</h2>"
    steady = pe.render_report(pe.estimate(make_worked_example()))  # about 229 hours
    assert "<h2>Next step</h2>" in steady and marker not in steady

    small = make_worked_example()
    small["jobs"] = [j for j in small["jobs"] if j["name"] == "warehouse_daily"]
    small["cost_options"] = [
        c for c in small["cost_options"] if "warehouse_daily" in c.get("label", "")
    ]
    light = pe.render_report(pe.estimate(small))  # about 10 hours
    assert marker in light
