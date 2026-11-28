import unittest
from datetime import date, datetime, timedelta

from analytics import Market, diagnose, eligible, observe, traffic_metrics
from applicant_examples import minimum_experience_years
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
    def test_published_minimum_is_separate_from_typical_grade_experience(self):
        row = vacancy()
        row.update(grade="junior", description="Требуется коммерческий опыт от 3 лет.")
        candidates = {str(i): {"role": role, "grade": grade, "experience_years": years}
                      for i, (role, grade, years) in enumerate([
                          ("Аналитик", "junior", "2"), ("Аналитик", "junior", "3"),
                          ("Аналитик", "middle", "4"), ("Другой", "junior", "6"),
                          ("Аналитик", "junior", "")])}
        apps = [dict(application_id=k, candidate_id=k, applied_at=START.isoformat(), status_is_known="true")
                for k in candidates]
        obs = observe(row, END, {}, apps, candidates, {})
        self.assertEqual(obs.quality["explicit_experience"],
                         dict(minimum_years=3, observed=4, meets=3, profile_observed=2, profile_meets=1))
        self.assertEqual(obs.quality["profile_counts"]["relevant"], 1)
        self.assertIsNone(minimum_experience_years("Льготы для детей от 3 лет."))
        self.assertEqual(minimum_experience_years("Не менее 4 лет коммерческого опыта."), 4)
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
        self.assertEqual(obs.quality["applications_without_action"], 3)
        self.assertEqual(obs.quality["mature_without_action"], 2)
        self.assertEqual(obs.quality["first_action_coverage"], 0.25)
        self.assertEqual(obs.quality["mature_without_timely_decision"], 2)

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
        report = diagnose(obs, Market([]), END)
        raw = report["funnel_transitions"]["invite_to_interview"]
        cohort = report["metric_details"]["invite_to_interview"]
        self.assertEqual((raw["numerator"], raw["denominator"], raw["maturity_days"]), (3, 6, None))
        self.assertEqual((cohort["numerator"], cohort["denominator"], cohort["maturity_days"]), (3, 3, 21))
        self.assertFalse(cohort["eligible"])
        self.assertEqual(cohort["period_start"], START.isoformat())
        self.assertEqual(raw["period_end"], END.isoformat())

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
        self.assertEqual(result["theoretical_gap"], (20 - 1) * 30)
        self.assertEqual(result["problem_categories"], ["visibility"])
        self.assertEqual(result["projected_effect_7d"], (20 - 1) * 7)
        self.assertIsNone(result["action_effect"])
        self.assertEqual(result["responsibility"], "unknown")
        self.assertEqual(result["confidence_level"], "high")

    def test_fallback_requires_independent_employers_and_sufficient_bases(self):
        market = Market(self.peers[:4])
        result = diagnose(self.target, market, END)
        self.assertIsNone(result["benchmark_metrics"]["views_per_day"])
        self.assertEqual(result["diagnostic_status"], "insufficient")
        self.assertIsNone(result["theoretical_gap"])
        weak = diagnose(self.target, Market(self.peers[:10]), END)
        self.assertEqual(weak["confidence_level"], "low")

    def test_very_recent_vacancy_abstains(self):
        row = vacancy()
        row["published_at"] = END.isoformat()
        obs = example(row)
        result = diagnose(obs, Market(self.peers), END)
        self.assertEqual(result["diagnostic_status"], "insufficient")
        self.assertIsNone(result["priority_score"])
        self.assertIsNone(result["severity"])
        self.assertEqual(result["problem_categories"], [])
        self.assertIsNone(result["platform_action"])
        self.assertIn("04.12.2026", result["next_action"])

    def test_poor_page_view_coverage_blocks_all_clear_but_keeps_measured_signals(self):
        at = datetime.combine(START, datetime.min.time())
        def timely(i):
            return at, "true", at.isoformat(), [("invited", 1)]
        def measured(row):
            obs = example(row, n=24, days=1, events_by_index=timely)
            obs.values["linked_ctr"] = 0.1
            obs.bases["linked_ctr"] = 1000
            obs.numerators["linked_ctr"] = 100
            obs.quality["traffic_coverage"]["linked_ctr"] = 1
            return obs
        market = Market([measured(vacancy(f"p{i}", f"c{i % 12}")) for i in range(36)])
        target = measured(vacancy())
        report = diagnose(target, market, END)
        self.assertEqual(report["diagnostic_status"], "insufficient")
        self.assertIn("1 из 30", report["cause_with_evidence"])
        target.values["linked_ctr"] = 0.01
        target.numerators["linked_ctr"] = 10
        self.assertEqual(diagnose(target, market, END)["primary_metric"], "linked_ctr")

    def test_archived_vacancies_keep_historical_measurements_and_no_open_task(self):
        market = Market(self.peers)
        for state in ("closed", "withdrawn"):
            with self.subTest(state=state):
                row = vacancy()
                row.update(status=state, closed_at=END.isoformat())
                result = diagnose(example(row, views=1), market, END)
                self.assertEqual(result["problem_category"], "visibility")
                self.assertIsNotNone(result["theoretical_gap"])
                for key in ("employer_action", "platform_action", "priority_score", "projected_effect_7d"):
                    self.assertIsNone(result[key])

    def test_backlog_market_prefers_same_city_and_age_then_reports_zero_distribution(self):
        at = datetime.combine(START, datetime.min.time())
        def decision(i):
            return at, "true", at.isoformat(), [("invited", 1)]
        peers = []
        for i in range(40):
            row = vacancy(f"p{i}", f"firm{i % 15}")
            row["remote"] = "office" if i >= 5 else "hybrid"
            peers.append(example(row, n=12, events_by_index=decision if i < 35 else None))
        # Older vacancies in the exact work format give a different median.
        for i in range(50):
            row = vacancy(f"old{i}", f"firm{i % 15}")
            row["published_at"] = (START - timedelta(days=100)).isoformat()
            peers.append(example(row, n=12))
        result = diagnose(example(n=12), Market(peers), END)
        detail = result["metric_details"]["share_unprocessed_7d"]
        self.assertEqual(detail["benchmark_sample_size"], 40)
        self.assertEqual(detail["benchmark_company_count"], 15)
        self.assertEqual(detail["benchmark_zero_count"], 35)
        self.assertEqual(detail["benchmark_expanded_dimensions"], ["remote"])
        self.assertEqual(detail["benchmark_p75"], 0)
        self.assertEqual(result["benchmark_metrics"]["share_unprocessed_7d"], 0)

    def test_traffic_comparison_keeps_grade_even_if_larger_group_available(self):
        peers = self.peers[:8]
        for i in range(8, 40):
            row = vacancy(f"v{i}", f"c{i % 12}")
            row["grade"] = "senior"
            peers.append(example(row))
        value, size, companies, segment = Market(peers).benchmark(self.target, "views_per_day")
        self.assertEqual(size, 8)
        self.assertEqual(companies, 8)
        self.assertIn("middle", segment)

    def test_numeric_copy_and_model_rules_on_observed_metrics(self):
        at = datetime.combine(START, datetime.min.time())
        def timely(i):
            return at, "true", (at + timedelta(hours=12)).isoformat(), [
                ("invited" if i % 2 else "rejected_screening", 12)]
        peers = [example(vacancy(f"m{i}", f"c{i % 12}"), n=48, events_by_index=timely) for i in range(36)]
        market = Market(peers)
        healthy = example(n=48, events_by_index=timely)
        conclusion = diagnose(healthy, market, END)
        self.assertEqual(conclusion["diagnostic_status"], "normal")
        self.assertEqual(conclusion["next_action"], "Сейчас ничего менять не требуется.")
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

    def test_traffic_needs_matching_pairs_on_both_surfaces_and_excludes_direct(self):
        rows = [(START, "search", 50, 40, 4, None, 3),
                (START, "recommendation", 100, 80, 2, None, 0),
                (START, "direct", None, None, None, 160, None),
                (END, "search", 100, 90, None, None, None),
                (END, "recommendation", 50, None, 5, None, 1)]
        values, bases, funnel, quality = traffic_metrics(rows, START, END, {})
        self.assertEqual(values["linked_ctr"], 6/120)
        self.assertEqual(bases["linked_ctr"], 120)
        self.assertEqual(values["delivery_rate"], 120/150)
        self.assertEqual(funnel["direct_views"], 160)
        self.assertEqual(funnel["linked_views"], 6)
        self.assertEqual(quality["traffic_coverage"]["linked_ctr"], 1/30)

    def test_candidates_exclude_old_resolved_unknown_closed_and_repeat_people(self):
        stamp = datetime.combine(START, datetime.min.time()).isoformat()
        apps, events = [], {}
        for i, (candidate, status, known) in enumerate([
                ("p1", "new", True), ("p1", "viewed", True), ("p2", "", False),
                ("p3", "withdrawn", True), ("p4", "invited", True)]):
            apps.append(dict(application_id=str(i), candidate_id=candidate,
                             applied_at=stamp, status=status, status_is_known=str(known)))
            if status == "invited":
                events[str(i)] = {"invited": datetime.fromisoformat(stamp) + timedelta(days=12)}
        obs = observe(vacancy(), END, {}, apps, {}, events)
        self.assertEqual(obs.quality["observed_waiting_candidates"], 1)
        row = vacancy()
        row.update(status="closed", closed_at=END.isoformat())
        closed = observe(row, END, {}, apps, {}, events)
        self.assertIsNone(closed.quality["observed_waiting_candidates"])

    def test_week_scenario_requires_stable_volume_and_active_publication(self):
        obs = example(views=2)
        obs.quality["prior_views"] = 1000
        report = diagnose(obs, Market(self.peers), END)
        self.assertIsNotNone(report["theoretical_gap"])
        self.assertIsNone(report["projected_effect_7d"])
        obs.row.update(status="closed", closed_at=END.isoformat())
        self.assertIsNone(diagnose(obs, Market(self.peers), END)["projected_effect_7d"])

    def test_measured_evidence_changes_responsibility_at_same_funnel_stage(self):
        def sample(row, opportunities, impressions, clicks, errors, salary="true", sessions=100):
            row["salary_shown_in_card"] = salary
            traffic, demand = [], {}
            for offset in range(-28, 30):
                day = START + timedelta(days=offset)
                demand[day] = dict(search=100 if offset < 0 else sessions, recommendation=100 if offset < 0 else sessions)
                if offset >= 0:
                    for source in ("search", "recommendation"):
                        traffic.append((day, source, opportunities, impressions, clicks, None, errors))
            return observe(row, END, {}, [], {}, {}, traffic, demand)
        peers = [sample(vacancy(f"t{i}", f"c{i % 12}"), 100, 80, 8, 0) for i in range(36)]
        market = Market(peers)
        for expected, counts in [
            ("platform", (100, 20, 2, 55)), ("external", (25, 20, 2, 0, "true", 20)),
            ("shared", (100, 20, 0, 55, "false")), ("shared", (100, 80, 1, 0, "false")),
            ("unknown", (100, 80, 1, 0, "true"))]:
            with self.subTest(expected=expected):
                report = diagnose(sample(vacancy(), *counts), market, END)
                self.assertEqual(report["responsibility"], expected)
                self.assertEqual(report["problem_category"], "visibility")
                self.assertTrue(report["responsibility_evidence"])
                self.assertIsNone(report["action_effect"])
                if expected == "platform":
                    self.assertIn("30.10.2026", report["employer_action"])
                    self.assertIn("28.11.2026", report["employer_action"])
                    self.assertEqual(report["next_action"], report["platform_action"])


if __name__ == "__main__":
    unittest.main()
