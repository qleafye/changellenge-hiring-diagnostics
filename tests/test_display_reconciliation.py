"""Reconcile published diagnostic numbers against timestamped employer records."""

import csv
import hashlib
import json
import shutil
import subprocess
import sys
from collections import Counter, defaultdict
from datetime import date, datetime, time, timedelta
from pathlib import Path
from statistics import median

import pytest


ROOT = Path(__file__).resolve().parents[1]
GRADE_ORDER = ("intern", "junior", "middle", "senior")
EXPERIENCE = dict(zip(GRADE_ORDER, ((0, 0), (0, 2), (2, 5), (5, 12))))
FUNNEL_EVENTS = {"invites": "invited", "interviews": "interviewed", "offers": "offered", "hires": "hired"}
COHORTS = {
    "invite_to_interview": ("invited", "interviewed", 21),
    "interview_to_offer": ("interviewed", "offered", 7),
    "offer_to_hire": ("offered", "hired", 7),
}


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def observed_ratio(numerator, denominator):
    return round(numerator / denominator, 5) if denominator else None


@pytest.fixture(scope="module")
def dashboard():
    return read_json(ROOT / "public/dashboard.json")


@pytest.fixture(scope="module")
def csv_snapshot(dashboard):
    data = ROOT / "data"
    tables = ("vacancies", "vacancy_daily", "vacancy_traffic_daily", "applications", "application_events", "candidates")
    if any(not (data / f"{name}.csv").is_file() for name in tables):
        pytest.skip("Full CSV export required. Run python -X utf8 generate.py.")

    def read(name):
        with (data / f"{name}.csv").open(encoding="utf-8-sig", newline="") as source:
            yield from csv.DictReader(source)

    vacancies = {row["vacancy_id"]: row for row in read("vacancies") if row["company_id"] == "c01"}
    assert len(vacancies) == len(dashboard["vacancies"]) == 18
    assert vacancies.keys() == {row["vacancy_id"] for row in dashboard["vacancies"]}

    daily, traffic, applications, events = (defaultdict(dict) for _ in range(4))
    for row in read("vacancy_daily"):
        if row["vacancy_id"] in vacancies:
            daily[row["vacancy_id"]][row["date"]] = row
    for row in read("vacancy_traffic_daily"):
        if row["vacancy_id"] in vacancies:
            traffic[row["vacancy_id"]].setdefault(row["date"], {})[row["source"]] = row
    application_ids, candidate_ids = set(), set()
    for row in read("applications"):
        if row["vacancy_id"] in vacancies:
            application_ids.add(row["application_id"])
            candidate_ids.add(row["candidate_id"])
            applications[row["vacancy_id"]][row["application_id"]] = row
    for row in read("application_events"):
        if row["application_id"] in application_ids:
            events[row["application_id"]][row["event_type"]] = datetime.fromisoformat(row["event_at"])
    candidates = {row["candidate_id"]: row for row in read("candidates") if row["candidate_id"] in candidate_ids}
    return vacancies, daily, traffic, applications, events, candidates


def paired_daily_counts(days, *counters):
    required = {"search", "recommendation"}
    return {
        day: tuple(sum(int(surfaces[source][key]) for source in required) for key in counters)
        for day, surfaces in days.items()
        if required <= surfaces.keys() and all(surfaces[source][key] != "" for source in required for key in counters)
    }


def assert_rate(vacancy, section, metric, numerator, denominator, maturity_days=None):
    fact = vacancy[section][metric]
    assert fact["numerator"] == numerator, (vacancy["vacancy_id"], section, metric)
    assert fact["denominator"] == denominator
    assert fact["value"] == observed_ratio(numerator, denominator)
    assert fact["maturity_days"] == maturity_days
    assert fact["period_start"] == vacancy["published_at"]
    assert fact["period_end"] == (vacancy["closed_at"] or vacancy["calculated_at"])
    assert fact["definition"].strip()
    assert fact["sources"]
    if section == "metric_details":
        assert fact["value"] == vacancy["actual_metrics"][metric]


def window(raw, dashboard):
    return raw["published_at"], min(raw["closed_at"] or dashboard["as_of"], dashboard["as_of"])


def test_all_vacancy_traffic_counts_and_bases(dashboard, csv_snapshot):
    vacancies, daily, traffic, applications, _, _ = csv_snapshot
    for out in dashboard["vacancies"]:
        key = out["vacancy_id"]
        start, end = window(vacancies[key], dashboard)
        days = {d: row for d, row in traffic[key].items() if start <= d <= end}
        total_views = {d: int(row["views"]) for d, row in daily[key].items() if start <= d <= end and row["views"] != ""}
        direct = {d: int(row["direct"]["direct_views"]) for d, row in days.items() if row.get("direct", {}).get("direct_views", "") != ""}
        impressions = paired_daily_counts(days, "impressions")
        opportunities = paired_daily_counts(days, "eligible_opportunities")
        ctr = paired_daily_counts(days, "linked_views", "impressions")
        totals = {
            "views": sum(total_views.values()) if total_views else None,
            "direct_views": sum(direct.values()) if direct else None,
            "impressions": sum(value for (value,) in impressions.values()) if impressions else None,
            "linked_views": sum(linked for linked, _ in ctr.values()) if ctr else None,
        }
        assert {k: out["funnel"][k] for k in totals} == totals, key
        assert out["quality"]["days_observed"] == len(total_views)
        aligned = bool(total_views and total_views.keys() == ctr.keys() == direct.keys())
        assert out["quality"]["view_sources_aligned"] == aligned
        if aligned:
            assert totals["direct_views"] + totals["linked_views"] == totals["views"]
        observed_days = out["quality"]["traffic_observed_days"]
        assert {metric: observed_days[metric] for metric in ("direct_views", "impressions_per_day", "linked_ctr")} == {
            "direct_views": len(direct), "impressions_per_day": len(impressions), "linked_ctr": len(ctr),
        }
        applies_with_views = sum(row["applied_at"][:10] in total_views for row in applications[key].values())
        for section in ("funnel_transitions", "metric_details"):
            assert_rate(out, section, "view_to_apply", applies_with_views if total_views else None, sum(total_views.values()))
            assert_rate(out, section, "linked_ctr", totals["linked_views"], sum(shown for _, shown in ctr.values()))
            assert out[section]["view_to_apply"]["observed_days"] == len(total_views)
            assert out[section]["linked_ctr"]["observed_days"] == len(ctr)
        assert_rate(out, "metric_details", "impressions_per_day", totals["impressions"], len(impressions))
        opportunity_total = sum(n for (n,) in opportunities.values()) if opportunities else None
        assert_rate(out, "metric_details", "opportunities_per_day", opportunity_total, len(opportunities))


def hiring_history(applications, event_log, start, end):
    for aid, row in applications.items():
        applied = datetime.fromisoformat(row["applied_at"])
        if not start <= applied.date() <= end.date():
            continue
        history = {event: stamp for event, stamp in event_log[aid].items() if applied <= stamp <= end}
        yield row, applied, history


def test_all_vacancy_stage_counts_and_mature_cohorts(dashboard, csv_snapshot):
    vacancies, _, _, applications, event_log, _ = csv_snapshot
    for out in dashboard["vacancies"]:
        key = out["vacancy_id"]
        first, last = window(vacancies[key], dashboard)
        end = datetime.combine(date.fromisoformat(last), time.max)
        histories = list(hiring_history(applications[key], event_log, date.fromisoformat(first), end))
        all_events = Counter(event for _, _, history in histories for event in history)
        assert out["funnel"]["applies"] == len(histories), key
        for stage, event in FUNNEL_EVENTS.items():
            assert out["funnel"][stage] == all_events[event], (key, stage)

        week = timedelta(days=7)
        mature = [(applied, history) for _, applied, history in histories if end - applied >= week]
        timely_invites = sum("invited" in history and history["invited"] - applied <= week for applied, history in mature)
        assert_rate(out, "funnel_transitions", "apply_to_invite", all_events["invited"], len(histories))
        assert_rate(out, "metric_details", "apply_to_invite", timely_invites, len(mature), 7)
        for metric, (before, after, days) in COHORTS.items():
            horizon = timedelta(days=days)
            known_cohort = [history for row, _, history in histories if row["status_is_known"] == "true"
                            and before in history and history[before] + horizon <= end]
            advanced = sum(after in h and h[before] <= h[after] <= h[before] + horizon for h in known_cohort)
            assert_rate(out, "funnel_transitions", metric, all_events[after], all_events[before])
            assert_rate(out, "metric_details", metric, advanced, len(known_cohort), days)
            observed_durations = [(h[after] - h[before]).total_seconds() / 86400 for _, _, h in histories
                                  if before in h and after in h and h[before] <= h[after]]
            duration = metric + "_days"
            assert out["metric_details"][duration]["denominator"] == len(observed_durations)
            assert out["actual_metrics"][duration] == (round(median(observed_durations), 5) if observed_durations else None)
        decided = all_events["hired"] + all_events["offer_declined"]
        assert_rate(out, "metric_details", "offer_accept", all_events["hired"], decided)


def classify(candidate, vacancy):
    level, target = candidate.get("grade"), vacancy["grade"]
    if level not in GRADE_ORDER or not candidate.get("role") or not candidate.get("experience_years"):
        return "unknown"
    if candidate["role"] != vacancy["role"]:
        return "other"
    low, high = EXPERIENCE[target]
    years = float(candidate["experience_years"])
    if level != target:
        return "over" if GRADE_ORDER.index(level) > GRADE_ORDER.index(target) else "under"
    return "over" if years > high else "under" if years < low else "relevant"


def test_all_vacancy_profile_counts_and_denominators(dashboard, csv_snapshot):
    vacancies, _, _, applications, event_log, candidates = csv_snapshot
    shares = {"relevant": "share_relevant", "over": "share_overqualified", "under": "share_underqualified", "other": "share_other_role"}
    for out in dashboard["vacancies"]:
        vacancy = vacancies[out["vacancy_id"]]
        start, end = window(vacancy, dashboard)
        histories = hiring_history(applications[out["vacancy_id"]], event_log, date.fromisoformat(start),
                                   datetime.combine(date.fromisoformat(end), time.max))
        people = [candidates.get(row["candidate_id"], {}) for row, _, _ in histories]
        buckets = Counter(classify(person, vacancy) for person in people)
        known = len(people) - buckets["unknown"]
        assert out["profile"]["n_applies"] == len(people)
        assert out["quality"]["profile_counts"] == {key: buckets[key] for key in (*shares, "unknown")}
        assert_rate(out, "metric_details", "share_relevant", buckets["relevant"], known)
        for kind, metric in shares.items():
            assert out["profile"][metric] == observed_ratio(buckets[kind], known), (out["vacancy_id"], metric)
        salary = vacancy["salary_to"]
        expected = [float(person["expected_salary"]) for person in people if salary and person.get("expected_salary")]
        above = sum(value > float(salary) for value in expected)
        assert out["quality"]["salary_above_range_count"] == above
        assert_rate(out, "metric_details", "share_salary_above_range", above, len(expected))
        assert out["profile"]["share_salary_above_range"] == observed_ratio(above, len(expected))


def test_reported_examples_belong_to_the_same_vacancy(dashboard):
    row = next(vacancy for vacancy in dashboard["vacancies"] if vacancy["vacancy_id"] == "v0001")
    funnel, transition = row["funnel"], row["funnel_transitions"]
    assert (funnel["impressions"], funnel["views"], funnel["linked_views"], funnel["direct_views"]) == (7574, 836, 740, 96)
    assert round(100 * transition["linked_ctr"]["value"], 1) == 9.8
    assert (funnel["invites"], funnel["interviews"]) == (11, 8)
    assert_rate(row, "funnel_transitions", "invite_to_interview", 8, 11)
    assert_rate(row, "metric_details", "invite_to_interview", 5, 5, 21)
    assert row["actual_metrics"]["opportunities_per_day"] == observed_ratio(9117, 43)
    assert row["actual_metrics"]["impressions_per_day"] == observed_ratio(7574, 43)


def test_one_vacancy_per_problem_even_with_repeated_signals(dashboard):
    assignments = Counter()
    raw_assignments = Counter()
    for vacancy in dashboard["vacancies"]:
        raw = [vacancy["problem_category"], *(signal["category"] for signal in vacancy["secondary_signals"])]
        expected = list(dict.fromkeys(category for category in raw if category))
        assert vacancy["problem_categories"] == expected
        if vacancy["status"] == "open":
            key = vacancy["vacancy_id"]
            raw_assignments.update((key, category) for category in raw if category)
            assignments.update((key, category) for category in vacancy["problem_categories"])
    assert raw_assignments["v0011", "process"] >= 2
    assert assignments == dict.fromkeys(raw_assignments, 1)


def test_release_export_and_ai_reference_the_same_numbers(dashboard, tmp_path):
    paths = ("scripts/package_site.py", "scripts/prepare_insights.py", "index.html", "app.css", "app.js", "display_copy.js",
             "changellenge-tokens.css", "logo-changellenge-dark.svg", "public/dashboard.json", "public/insights.json",
             "ai/inputs.json", "ai/reviewed-files.json")
    for name in paths:
        target = tmp_path / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / name, target)

    command = [sys.executable, "-X", "utf8", str(tmp_path / "scripts/package_site.py")]
    result = subprocess.run(command, check=True, capture_output=True, encoding="utf-8")
    exported = read_json(tmp_path / "dist/public/dashboard.json")
    insights_path = tmp_path / "dist/public/insights.json"
    assert insights_path.is_file(), result.stdout
    insights = read_json(insights_path)
    packets = read_json(tmp_path / "ai/inputs.json")
    assert insights.keys() == packets.keys() == {vacancy["vacancy_id"] for vacancy in exported["vacancies"]}
    for vacancy in exported["vacancies"]:
        key = vacancy["vacancy_id"]
        packet = {k: v for k, v in packets[key].items() if k != "input_hash"}
        digest = hashlib.sha256(json.dumps(packet, ensure_ascii=False, sort_keys=True).encode()).hexdigest()
        assert vacancy.pop("ai_input_hash") == insights[key]["input_hash"] == packets[key]["input_hash"] == digest
        context = packet["diagnosis"]
        for field in ("funnel", "actual_metrics", "benchmark_metrics", "responsibility", "employer_action"):
            assert context[field] == vacancy[field], (key, field)
    assert exported == dashboard

    snapshot = tmp_path / "public/dashboard.json"
    exported["vacancies"][0]["employer_action"] = "Изменённое действие"
    snapshot.write_text(json.dumps(exported, ensure_ascii=False), encoding="utf-8")
    subprocess.run(command, check=True, capture_output=True, encoding="utf-8")
    assert read_json(tmp_path / "dist/public/dashboard.json") == exported
    assert not insights_path.exists()
