import unittest
from datetime import date, datetime, timedelta

from analytics import Market, diagnose, eligible, observe
from evaluation import scores


END = date(2026, 11, 28)
START = END - timedelta(days=29)


def vacancy(key="v_demo", company="employer"):
    return dict(vacancy_id=key, company_id=company, role="Аналитик", grade="middle",
                city="Москва", remote="hybrid", salary_from="100000", salary_to="150000",
                published_at=START.isoformat(), closed_at="", status="open")


def example(base=None, views=20, days=30, n=0, events_by_index=None, candidate_grade="middle"):
    row = base or vacancy()
    exposure = {START + timedelta(days=i): str(views) for i in range(days)}
    people = {"p": {"grade": candidate_grade, "role": "Аналитик", "experience_years": "3", "expected_salary": "120000"}}
    apps, events = [], {}
    for i in range(n):
        app_id = str(i)
        at, status, first, sequence = events_by_index(i) if events_by_index else (
            datetime.combine(START, datetime.min.time()), "true", "", [])
        apps.append(dict(application_id=app_id, applied_at=at.isoformat(), first_hr_action_at=first,
                         status_is_known=status, candidate_id="p"))
        events[app_id] = {kind: at + timedelta(hours=h) for kind, h in sequence}
    return observe(row, END, exposure, apps, people, events)


class ObservationTests(unittest.TestCase):
    def test_missing_exposure_and_observed_zero(self):
        missing = example(views="", n=2)
        self.assertIsNone(missing.values["views_per_day"])
        self.assertIsNone(missing.values["view_to_apply"])
        self.assertEqual(missing.quality["applies_with_views"], 0)
        zero = example(views=0)
        self.assertEqual(zero.values["views_per_day"], 0)
        self.assertTrue(eligible(zero, "views_per_day"))
        self.assertIsNone(zero.values["view_to_apply"])

    def test_first_view_is_not_a_decision_and_fresh_apps_are_censored(self):
        early = datetime(2026, 11, 1, 12)
        recent = datetime(2026, 11, 27, 12)
        def path(i):
            return [(early, "true", early.isoformat(), [("viewed_by_hr", 0)]),
                    (early, "true", "", [("invited", 168.1)]),
                    (early, "true", "", [("rejected_screening", 168)]),
                    (recent, "true", "", [])][i]
        obs = example(n=4, events_by_index=path)
        self.assertEqual(obs.bases["share_unprocessed_7d"], 3)
        self.assertAlmostEqual(obs.values["share_unprocessed_7d"], 2 / 3)
        self.assertEqual(obs.values["apply_to_invite"], 0)
        self.assertEqual(obs.values["median_hours_to_first_action"], 0)

    def test_partial_coverage_uses_only_applications_on_measured_days(self):
        at = datetime.combine(START, datetime.min.time())
        obs = example(days=1, views=20, n=2, events_by_index=lambda i: (at + timedelta(days=i), "true", "", []))
        self.assertEqual(obs.values["view_to_apply"], 1 / 20)
        self.assertEqual(obs.funnel["applies"], 2)
        self.assertFalse(eligible(obs, "view_to_apply"))

    def test_decided_offers_do_not_include_unknown_or_pending(self):
        at = datetime.combine(START, datetime.min.time())
        def path(i):
            sequence = [("invited", 4)]
            if i < 3:
                sequence.extend([("interviewed", 100), ("offered", 140)])
            if i == 0:
                sequence.append(("hired", 170))
            if i == 1:
                sequence.append(("offer_declined", 180))
            return at, "true" if i < 3 else "false", "", sequence
        obs = example(n=6, events_by_index=path)
        self.assertEqual(obs.values["offer_accept"], 0.5)
        self.assertEqual(obs.bases["offer_accept"], 2)
        self.assertEqual(obs.quality["post_invite_status_coverage"], 0.5)
        self.assertFalse(eligible(obs, "offer_accept"))
        self.assertEqual(obs.bases["invite_to_interview"], 3)
        self.assertEqual(obs.values["invite_to_interview_days"], 4)
        self.assertEqual(obs.funnel["rejects_by_candidate"], 1)

    def test_before_closure_only_and_no_future_outcomes(self):
        at = datetime.combine(START, datetime.min.time())
        row = vacancy()
        row.update(closed_at=(START + timedelta(days=2)).isoformat(), status="withdrawn")
        obs = example(row, n=2, events_by_index=lambda i: (at + timedelta(days=3 * i), "true", "",
                                                            [("invited", 12), ("interviewed", 100)]))
        self.assertEqual(obs.age, 3)
        self.assertEqual(obs.funnel["applies"], 1)
        self.assertEqual(obs.funnel["invites"], 1)
        self.assertEqual(obs.funnel["interviews"], 0)
        self.assertEqual(obs.bases["invite_to_interview"], 0)


class DiagnosticTests(unittest.TestCase):
    def setUp(self):
        self.target = example(views=1)
        self.peers = [example(vacancy(f"v{i}", f"c{i % 10}"), views=20) for i in range(35)]

    def test_whole_employer_excluded_even_in_fallback(self):
        siblings = [example(vacancy(f"s{i}"), views=1000) for i in range(65)]
        market = Market(self.peers + [self.target] + siblings)
        peer, count, companies, segment = market.benchmark(self.target, "views_per_day")
        self.assertEqual((peer, count, companies), (20, 35, 10))
        self.assertIn("Москва", segment)
        result = diagnose(self.target, market, END)
        self.assertEqual(result["problem_category"], "visibility")
        self.assertEqual(result["potential_impact"], (20 - 1) * 30)
        self.assertEqual(result["confidence_level"], "high")

    def test_fallback_requires_independent_employers_and_sufficient_bases(self):
        market = Market(self.peers[:4])
        result = diagnose(self.target, market, END)
        self.assertIsNone(result["benchmark_metrics"]["views_per_day"])
        self.assertEqual(result["diagnostic_status"], "insufficient")
        self.assertIsNone(result["potential_impact"])
        weak = diagnose(self.target, Market(self.peers[:10]), END)
        self.assertEqual(weak["confidence_level"], "low")

    def test_very_recent_vacancy_abstains(self):
        row = vacancy()
        row["published_at"] = END.isoformat()
        obs = example(row)
        self.assertEqual(diagnose(obs, Market(self.peers), END)["diagnostic_status"], "insufficient")

    def test_choose_standard_broader_cohort_before_small_exact_group(self):
        peers = self.peers[:8]
        for i in range(8, 40):
            row = vacancy(f"v{i}", f"c{i % 12}")
            row["grade"] = "senior"
            peers.append(example(row))
        value, size, companies, segment = Market(peers).benchmark(self.target, "views_per_day")
        self.assertEqual(size, 40)
        self.assertEqual(companies, 12)
        self.assertNotIn("middle", segment)

    def test_numeric_copy_and_model_rules_on_observed_metrics(self):
        at = datetime.combine(START, datetime.min.time())
        def timely(i):
            return at, "true", (at + timedelta(hours=12)).isoformat(), [
                ("invited" if i % 2 else "rejected_screening", 12)]
        peers = [example(vacancy(f"m{i}", f"c{i % 12}"), n=48, events_by_index=timely) for i in range(36)]
        market = Market(peers)
        healthy = example(n=48, events_by_index=timely)
        self.assertEqual(diagnose(healthy, market, END)["diagnostic_status"], "normal")
        attraction = example(n=8, events_by_index=timely)
        queue = example(n=48)
        cohort = example(n=48, events_by_index=timely, candidate_grade="senior")
        for item, cat in [(attraction, "attraction"), (queue, "process"), (cohort, "profile")]:
            report = diagnose(item, market, END)
            self.assertEqual(report["problem_category"], cat)
            self.assertTrue(any(c.isdigit() for c in report["cause_with_evidence"]))
            self.assertTrue(report["next_action"])

    def test_null_precision_and_recall_are_distinct_from_observed_zero(self):
        self.assertEqual(scores(set(), {"missing"}), (0, 0, 1, None, 0, 0))
        self.assertEqual(scores({"spurious"}, set()), (0, 1, 0, 0, None, 0))


if __name__ == "__main__":
    unittest.main()
