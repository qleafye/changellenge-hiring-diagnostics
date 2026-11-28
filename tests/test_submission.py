"""Release-level checks against the actual data the employer sees."""
import json
from pathlib import Path

import pytest

from scripts.prepare_insights import verify


ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def vacancies():
    return json.loads((ROOT / "public/dashboard.json").read_text(encoding="utf-8"))["vacancies"]


def test_portfolio_has_actionable_open_problems(vacancies):
    assert 15 <= len(vacancies) <= 18
    assert len({v["vacancy_id"] for v in vacancies}) == len(vacancies)
    assert {v["problem_category"] for v in vacancies} >= {"visibility", "attraction", "profile", "process"}
    assert {v["diagnostic_status"] for v in vacancies} >= {"normal", "insufficient", "problem"}
    assert any(v["status"] == "open" and v["diagnostic_status"] == "problem" for v in vacancies)


def test_diagnostic_evidence(vacancies):
    for v in vacancies:
        stages = [v["funnel"][k] for k in ("views", "applies", "invites", "interviews", "offers", "hires")]
        # Missing days of exposure can undercount views; downstream stages still nest.
        assert stages[1:] == sorted(stages[1:], reverse=True)
        assert v["evidence"] and v["recommendation"] and v["headline"]
        assert 0 <= v["priority_score"] <= 100
        if v["problem_category"]:
            assert v["success_metric"] and v["benchmark_sample_size"] >= v["benchmark_company_count"] > 0
        for forbidden in ("ground_truth", "true_fit_score", "injected_problems", "candidate_id"):
            assert forbidden not in json.dumps(v)


def test_published_quotes_match_archived_input(vacancies):
    packets = json.loads((ROOT / "ai/inputs.json").read_text(encoding="utf-8"))
    insights = json.loads((ROOT / "public/insights.json").read_text(encoding="utf-8"))
    assert insights
    assert insights.keys() <= {v["vacancy_id"] for v in vacancies}
    verify(packets, insights)
