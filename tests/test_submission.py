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


def test_missing_views_and_profile_denominators(vacancies):
    for v in vacancies:
        if v["quality"]["days_observed"] == 0:
            assert v["funnel"]["views"] is None
        shares = [v["profile"][k] for k in ("share_relevant", "share_underqualified",
                  "share_overqualified", "share_other_role")]
        if all(value is not None for value in shares):
            assert sum(shares) == pytest.approx(1, abs=0.0003)


def test_comparison_needs_both_texts():
    packets = {"demo": {"input_hash": "test", "sources": {"demo": "текст", "peer-1": "пример"}}}
    observation = {"quote": "текст", "source": "demo"}
    result = {"demo": {"input_hash": "test", "observations": [observation], "themes": []}}
    with pytest.raises(ValueError):
        verify(packets, result)
    observation["related_sources"] = [{"source": "peer-1", "quote": ""}]
    with pytest.raises(ValueError):
        verify(packets, result)
