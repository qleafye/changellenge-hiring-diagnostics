"""Verify that employer-visible CSV changes reach the published dashboard JSON."""

import csv
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[1]
TARGET = "v0011"
ANOTHER_ACTIVE_VACANCY = "v0010"


def copy_rows(source, destination, select, update=None):
    with source.open(encoding="utf-8-sig", newline="") as original:
        rows = csv.DictReader(original)
        with destination.open("w", encoding="utf-8", newline="") as output:
            writer = csv.DictWriter(output, fieldnames=rows.fieldnames)
            writer.writeheader()
            for row in rows:
                if select(row):
                    if update is not None:
                        update(row)
                    writer.writerow(row)


def change_rows(data, table, select, update=None):
    source = data / f"{table}.csv"
    destination = source.with_suffix(".tmp")
    copy_rows(source, destination, select, update)
    destination.replace(source)


def export_dashboard(data):
    output = data.parent / "dashboard.json"
    subprocess.run(
        [sys.executable, "-X", "utf8", str(data.parent.parent / "pipeline" / "analytics.py"),
         "--data-dir", str(data), "--output", str(output)],
        check=True, capture_output=True, encoding="utf-8",
    )
    return output.read_bytes()


def vacancy(dashboard):
    return next(row for row in json.loads(dashboard)["vacancies"] if row["vacancy_id"] == TARGET)


def is_target(row):
    return row["vacancy_id"] == TARGET


@pytest.fixture(scope="module")
def observed_data(tmp_path_factory):
    source = ROOT / "data"
    tables = (
        "companies", "vacancies", "applications", "application_events", "candidates",
        "vacancy_daily", "vacancy_traffic_daily", "market_demand_daily",
        "candidate_feedback", "ground_truth",
    )
    if any(not (source / f"{table}.csv").is_file() for table in tables):
        pytest.skip("Full CSV export required. Run python -X utf8 generate.py.")

    temp = tmp_path_factory.getbasetemp()
    pipeline = temp / "pipeline"
    pipeline.mkdir()
    for name in ("analytics.py", "responsibility.py", "applicant_examples.py", "feedback.py"):
        shutil.copyfile(ROOT / name, pipeline / name)
    folder = tmp_path_factory.mktemp("observed_csv") / "data"
    folder.mkdir()
    with (source / "vacancies.csv").open(encoding="utf-8-sig", newline="") as stream:
        roles = {row["role"] for row in csv.DictReader(stream)
                 if row["vacancy_id"] in {TARGET, ANOTHER_ACTIVE_VACANCY}}
    peers = set()
    companies = set()
    applications = set()
    candidates = set()
    target_applications = set()
    target_candidates = set()

    def keep_vacancy(row):
        if row["role"] not in roles and row["company_id"] != "c01":
            return False
        peers.add(row["vacancy_id"])
        companies.add(row["company_id"])
        return True

    def keep_application(row):
        if row["vacancy_id"] not in peers:
            return False
        applications.add(row["application_id"])
        candidates.add(row["candidate_id"])
        if is_target(row):
            target_applications.add(row["application_id"])
            target_candidates.add(row["candidate_id"])
        return True

    filters = {
        "vacancies": keep_vacancy,
        "applications": keep_application,
        "application_events": lambda row: row["application_id"] in applications,
        "candidates": lambda row: row["candidate_id"] in candidates,
        "companies": lambda row: row["company_id"] in companies,
        "vacancy_daily": lambda row: row["vacancy_id"] in peers,
        "vacancy_traffic_daily": lambda row: row["vacancy_id"] in peers,
        "market_demand_daily": lambda row: row["role"] in roles,
        "candidate_feedback": lambda row: row["vacancy_id"] in peers,
        "ground_truth": lambda row: row["vacancy_id"] in peers,
    }
    for table, select in filters.items():
        name = f"{table}.csv"
        copy_rows(source / name, folder / name, select)
    return folder, export_dashboard(folder), target_applications, target_candidates


@pytest.fixture
def mutation(tmp_path, observed_data):
    folder, before, applications, candidates = observed_data
    return shutil.copytree(folder, tmp_path / "data"), vacancy(before), applications, candidates


def test_salary_bounds_change_observed_midpoint(mutation):
    data, before, _, _ = mutation

    def change_salary(row):
        if is_target(row):
            row.update(salary_from="7000", salary_to="19000")

    change_rows(data, "vacancies", lambda row: True, change_salary)
    after = vacancy(export_dashboard(data))
    assert before["actual_metrics"]["salary_midpoint"] != 13000
    assert after["actual_metrics"]["salary_midpoint"] == 13000
    assert after["profile"]["share_salary_above_range"] > before["profile"]["share_salary_above_range"]
    assert after["benchmark_metrics"]["salary_midpoint"] == before["benchmark_metrics"]["salary_midpoint"]


def test_first_action_time_changes_processing_diagnosis(mutation):
    data, before, applications, _ = mutation
    first_actions = {}

    def move_action(row):
        if is_target(row) and row["first_hr_action_at"]:
            row["first_hr_action_at"] = row["applied_at"]
            first_actions[row["application_id"]] = row["applied_at"]

    def move_view_event(row):
        if row["event_type"] == "viewed_by_hr" and row["application_id"] in first_actions:
            row["event_at"] = first_actions[row["application_id"]]

    change_rows(data, "applications", lambda row: True, move_action)
    change_rows(data, "application_events", lambda row: True, move_view_event)
    after = vacancy(export_dashboard(data))
    metric = "median_hours_to_first_action"
    assert first_actions and first_actions.keys() <= applications
    assert before["primary_metric"] == metric
    assert before["problem_category"] == "process"
    assert before["actual_metrics"][metric] > 72
    assert after["actual_metrics"][metric] == 0
    assert after["metric_details"][metric]["denominator"] == len(first_actions)
    assert after["primary_metric"] != metric
    assert metric not in {row["metric"] for row in after["secondary_signals"]}


def test_candidate_roles_change_profile_shares(mutation):
    data, before, _, candidates = mutation

    def change_role(row):
        if row["candidate_id"] in candidates:
            row["role"] = "Тестировщик"

    change_rows(data, "candidates", lambda row: True, change_role)
    after = vacancy(export_dashboard(data))
    assert before["profile"]["share_relevant"] > 0
    assert after["profile"]["share_relevant"] == 0
    assert after["profile"]["share_other_role"] == 1
    assert after["profile"]["n_applies"] == before["profile"]["n_applies"]


def test_closure_keeps_history_and_ends_active_candidate_accounting(mutation):
    data, before, _, _ = mutation

    def close(row):
        if is_target(row):
            row.update(status="closed", closed_at="2026-11-28")

    change_rows(data, "vacancies", lambda row: True, close)
    payload = export_dashboard(data)
    after = vacancy(payload)
    assert before["status"] == "open"
    assert before["candidates_needing_attention"] is not None
    assert after["status"] == "closed"
    active = {row["vacancy_id"] for row in json.loads(payload)["vacancies"] if row["status"] == "open"}
    assert TARGET not in active
    assert ANOTHER_ACTIVE_VACANCY in active
    assert after["candidates_needing_attention"] is None
    assert after["projected_effect_7d"] is None
    assert after["funnel"] == before["funnel"]


def test_missing_views_stay_null_with_independent_linked_traffic(mutation):
    data, before, _, _ = mutation

    def clear_views(row):
        if is_target(row):
            row["views"] = ""

    change_rows(data, "vacancy_daily", lambda row: True, clear_views)
    after = vacancy(export_dashboard(data))
    assert before["funnel"]["views"] > 0
    assert after["funnel"]["views"] is None
    assert after["actual_metrics"]["views_per_day"] is None
    assert after["actual_metrics"]["view_to_apply"] is None
    assert not after["metric_details"]["view_to_apply"]["eligible"]
    assert before["actual_metrics"]["linked_ctr"] is not None
    assert after["actual_metrics"]["linked_ctr"] == before["actual_metrics"]["linked_ctr"]


def test_missing_observations_prevent_diagnosis(mutation):
    data, before, applications, _ = mutation
    for table in ("applications", "vacancy_daily", "vacancy_traffic_daily", "candidate_feedback"):
        change_rows(data, table, lambda row: not is_target(row))
    change_rows(data, "application_events", lambda row: row["application_id"] not in applications)
    after = vacancy(export_dashboard(data))
    assert before["diagnostic_status"] == "problem"
    assert after["diagnostic_status"] == "insufficient"
    assert after["confidence_level"] == "low"
    assert after["problem_category"] is None
    assert after["primary_metric"] is None
    assert after["theoretical_gap"] is None
    assert after["projected_effect_7d"] is None
    assert after["quality"]["days_observed"] == 0
    assert after["funnel"]["applies"] == 0
    assert after["secondary_signals"] == []


def test_dashboard_bytes_match_when_ground_truth_file_is_absent(mutation, observed_data):
    data, _, _, _ = mutation
    (data / "ground_truth.csv").unlink()
    assert export_dashboard(data) == observed_data[1]
