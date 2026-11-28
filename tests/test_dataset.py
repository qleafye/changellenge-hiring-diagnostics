import csv
import hashlib
import itertools
import json
import subprocess
import sys
import tempfile
import unittest
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PERIOD_START = date(2026, 6, 1)
AS_OF = date(2026, 11, 28)
FUNNEL_EVENTS = {
    "applied": "applies",
    "invited": "invites",
    "interviewed": "interviews",
    "offered": "offers",
    "hired": "hires",
    "rejected_screening": "rejects_by_company",
    "rejected_interview": "rejects_by_company",
    "offer_declined": "rejects_by_candidate",
    "withdrawn": "rejects_by_candidate",
}
VALID_NEXT = {
    "applied": ("viewed_by_hr", "withdrawn"),
    "viewed_by_hr": ("rejected_screening", "invited"),
    "invited": ("interviewed", "withdrawn"),
    "interviewed": ("offered", "rejected_interview"),
    "offered": ("hired", "offer_declined"),
}
FINAL_STATUS = {"applied": "new", "viewed_by_hr": "viewed", "interviewed": "interview", "offered": "offer"}
GRADE_BANDS = {"junior": (0, 2), "middle": (2, 5), "senior": (5, 12)}


class DatasetQualityTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory(dir=ROOT)
        cls.addClassCleanup(temp.cleanup)
        cls.output = Path(temp.name) / "first"
        cls.generate(cls.output)

    @staticmethod
    def generate(output, seed=42):
        result = subprocess.run(
            [sys.executable, "-X", "utf8", str(ROOT / "generate.py"), "--size", "small",
             "--seed", str(seed), "--out-dir", str(output)],
            check=True, text=True, capture_output=True, encoding="utf-8",
        )
        if "validation ok" not in result.stdout:
            raise AssertionError(result.stdout)

    def rows(self, filename):
        with (self.output / f"{filename}.csv").open(encoding="utf-8", newline="") as source:
            yield from csv.DictReader(source)

    def test_seed_is_byte_reproducible(self):
        other = self.output.parent / "second"
        self.generate(other)
        first = {f.name: hashlib.sha256(f.read_bytes()).hexdigest() for f in self.output.iterdir()}
        second = {f.name: hashlib.sha256(f.read_bytes()).hexdigest() for f in other.iterdir()}
        self.assertEqual(first, second)
        changed = self.output.parent / "changed"
        self.generate(changed, seed=43)
        self.assertNotEqual(first["applications.csv"], hashlib.sha256((changed / "applications.csv").read_bytes()).hexdigest())

    def test_raw_events_rebuild_funnel_and_exposure(self):
        companies = {row["company_id"] for row in self.rows("companies")}
        vacancies = {row["vacancy_id"]: row for row in self.rows("vacancies")}
        candidates = {row["candidate_id"]: row for row in self.rows("candidates")}
        self.assertEqual((len(companies), len(vacancies), len(candidates)), (25, 400, 7000))
        self.assertEqual({v["company_id"] for v in vacancies.values()}, companies)
        self.assertEqual(sum(v["company_id"] == "c01" for v in vacancies.values()), 18)
        self.assertTrue(all(c["resume_summary"] and "true_fit_score" not in c for c in candidates.values()))
        self.assertTrue(any(c["adjacent_specialization"] for c in candidates.values()))

        events = itertools.groupby(self.rows("application_events"), key=lambda row: row["application_id"])
        totals = defaultdict(Counter)
        pairs = set()
        unknown = 0
        for app, (application_id, app_events) in zip(self.rows("applications"), events, strict=True):
            vacancy_id, candidate_id = app["vacancy_id"], app["candidate_id"]
            self.assertEqual(app["application_id"], application_id)
            self.assertIn(candidate_id, candidates)
            self.assertNotIn((vacancy_id, candidate_id), pairs)
            pairs.add((vacancy_id, candidate_id))
            vacancy = vacancies[vacancy_id]
            previous_kind = None
            previous_at = None
            first_hr_action = None
            for event in app_events:
                kind, at = event["event_type"], event["event_at"]
                self.assertLessEqual(vacancy["published_at"], at[:10])
                self.assertLessEqual(at[:10], vacancy["closed_at"] or AS_OF.isoformat())
                if previous_kind is None:
                    self.assertEqual((kind, at), ("applied", app["applied_at"]))
                else:
                    self.assertIn(kind, VALID_NEXT.get(previous_kind, ()))
                    self.assertLessEqual(previous_at, at)
                if kind == "viewed_by_hr":
                    first_hr_action = at
                if kind in FUNNEL_EVENTS:
                    totals[vacancy_id, at[:10]][FUNNEL_EVENTS[kind]] += 1
                previous_kind, previous_at = kind, at
            self.assertEqual(first_hr_action or "", app["first_hr_action_at"])
            if app["status_is_known"] == "true":
                self.assertEqual(app["status"], FINAL_STATUS.get(previous_kind, previous_kind))
                self.assertEqual(app["status_updated_at"], previous_at)
            else:
                unknown += 1
                self.assertEqual(previous_kind, "invited")
                self.assertFalse(app["status"] or app["status_updated_at"] or app["withdrawn_reason"])
        self.assertGreater(unknown, 0)

        seen_days = defaultdict(list)
        hires = Counter()
        missing_views = measured_zeros = 0
        for exposure, funnel in zip(self.rows("vacancy_daily"), self.rows("funnel_daily"), strict=True):
            vacancy_id, day = exposure["vacancy_id"], exposure["date"]
            self.assertEqual((vacancy_id, day, exposure["views"]), (funnel["vacancy_id"], funnel["date"], funnel["views"]))
            self.assertEqual(exposure["impressions"], funnel["impressions"])
            daily = totals.pop((vacancy_id, day), Counter())
            for metric in set(FUNNEL_EVENTS.values()):
                self.assertEqual(int(funnel[metric]), daily[metric])
            if exposure["views"]:
                self.assertGreaterEqual(int(exposure["views"]), daily["applies"])
                measured_zeros += exposure["views"] == "0"
            else:
                missing_views += 1
            seen_days[vacancy_id].append(date.fromisoformat(day))
            hires[vacancy_id] += daily["hires"]
        self.assertFalse(totals)
        self.assertGreater(missing_views, 0)
        self.assertGreater(measured_zeros, 0)
        for vacancy_id, vacancy in vacancies.items():
            start = date.fromisoformat(vacancy["published_at"])
            end = date.fromisoformat(vacancy["closed_at"]) if vacancy["closed_at"] else AS_OF
            self.assertLessEqual(PERIOD_START, start)
            self.assertLessEqual(end, AS_OF)
            self.assertEqual(seen_days[vacancy_id], [start + timedelta(days=i) for i in range((end - start).days + 1)])
            self.assertEqual(bool(vacancy["closed_at"]), vacancy["status"] != "open")
            self.assertEqual(hires[vacancy_id] == int(vacancy["positions"]), vacancy["status"] == "closed")
            if vacancy["status"] == "withdrawn":
                self.assertEqual(hires[vacancy_id], 0)

    def test_traffic_links_and_observed_demo_scenarios(self):
        vacancies = {row["vacancy_id"]: row for row in self.rows("vacancies")}
        demand = {
            (row["role"], row["grade"], row["city"], row["date"], row["source"]): int(row["sessions"])
            for row in self.rows("market_demand_daily")
        }
        traffic = itertools.groupby(self.rows("vacancy_traffic_daily"), key=lambda row: (row["vacancy_id"], row["date"]))
        demo = defaultdict(Counter)
        for (key, rows), daily in zip(traffic, self.rows("vacancy_daily"), strict=True):
            vacancy_id, day = key
            self.assertEqual(key, (daily["vacancy_id"], daily["date"]))
            source_rows = list(rows)
            self.assertEqual([row["source"] for row in source_rows], ["search", "recommendation", "direct"])
            direct = source_rows[-1]
            self.assertFalse(any(direct[field] for field in ("eligible_opportunities", "impressions", "linked_views", "serving_errors")))
            impressions, views = [], [direct["direct_views"]]
            v = vacancies[vacancy_id]
            for row in source_rows[:2]:
                self.assertEqual(row["direct_views"], "")
                opportunities = int(row["eligible_opportunities"])
                errors = int(row["serving_errors"])
                self.assertLessEqual(0, errors)
                self.assertLessEqual(errors, opportunities)
                self.assertLessEqual(opportunities, demand[v["role"], v["grade"], v["city"], day, row["source"]])
                impressions.append(row["impressions"])
                views.append(row["linked_views"])
                if row["impressions"]:
                    self.assertLessEqual(int(row["impressions"]) + errors, opportunities)
                    if row["linked_views"]:
                        self.assertLessEqual(int(row["linked_views"]), int(row["impressions"]))
                if v["company_id"] == "c01":
                    counts = demo[vacancy_id]
                    counts["opportunities"] += opportunities
                    counts["errors"] += errors
                    if row["impressions"] and row["linked_views"]:
                        counts["paired_impressions"] += int(row["impressions"])
                        counts["linked_views"] += int(row["linked_views"])
                    else:
                        counts["unpaired"] += 1
            self.assertEqual(daily["impressions"], str(sum(map(int, impressions))) if all(impressions) else "")
            self.assertEqual(daily["views"], str(sum(map(int, views))) if all(views) else "")
            if v["company_id"] == "c01":
                demo[vacancy_id]["direct_views"] += int(direct["direct_views"] or 0)

        publish = date.fromisoformat(vacancies["v0002"]["published_at"])
        segment = tuple(vacancies["v0002"][field] for field in ("role", "grade", "city"))
        before, after = 0, 0
        for offset in range(28):
            for source in ("search", "recommendation"):
                before += demand[(*segment, (publish - timedelta(days=offset + 1)).isoformat(), source)]
                after += demand[(*segment, (publish + timedelta(days=offset)).isoformat(), source)]
        self.assertLess(after, 0.4 * before)
        self.assertGreater(demo["v0002"]["paired_impressions"] / demo["v0002"]["opportunities"], 0.7)
        self.assertGreater(demo["v0002"]["linked_views"] / demo["v0002"]["paired_impressions"], 0.08)
        for vacancy_id in ("v0003", "v0006"):
            counts = demo[vacancy_id]
            self.assertLess(counts["linked_views"] / counts["paired_impressions"], 0.04)
            self.assertGreater(counts["direct_views"], 0)
            self.assertEqual(vacancies[vacancy_id]["salary_shown_in_card"], "false")
        for vacancy_id in ("v0006", "v0016"):
            counts = demo[vacancy_id]
            self.assertLess(counts["paired_impressions"] / counts["opportunities"], 0.4)
            self.assertGreater(counts["errors"] / counts["opportunities"], 0.4)
        self.assertGreater(demo["v0016"]["linked_views"] / demo["v0016"]["paired_impressions"], 0.08)
        self.assertGreater(demo["v0017"]["unpaired"], 0)
        self.assertEqual(demo["v0017"]["paired_impressions"], 0)

    def test_profile_and_feedback_are_observable(self):
        vacancies = {row["vacancy_id"]: row for row in self.rows("vacancies")}
        candidates = {row["candidate_id"]: row for row in self.rows("candidates")}
        totals = defaultdict(Counter)
        for app in self.rows("applications"):
            v = vacancies[app["vacancy_id"]]
            c = candidates[app["candidate_id"]]
            cell = totals[v["vacancy_id"]]
            low, high = GRADE_BANDS[v["grade"]]
            cell["n"] += 1
            cell["relevant"] += c["role"] == v["role"] and c["grade"] == v["grade"] and low <= int(c["experience_years"]) <= high
            cell["above"] += int(c["expected_salary"]) > int(v["salary_to"])
            cell["known"] += app["status_is_known"] == "true"
            self.assertLessEqual(datetime.fromisoformat(app["applied_at"]).date(), AS_OF)
        for profile in self.rows("vacancy_applicant_profile"):
            cell = totals[profile["vacancy_id"]]
            self.assertEqual(int(profile["n_applies"]), cell["n"])
            for column, key in (("share_relevant", "relevant"), ("share_salary_above_range", "above"),
                                ("share_status_known", "known")):
                if cell["n"]:
                    self.assertEqual(profile[column], f"{cell[key] / cell['n']:.4f}")
                else:
                    self.assertEqual(profile[column], "")

        applicants = {(a["vacancy_id"], a["candidate_id"]) for a in self.rows("applications")}
        respondents = set()
        demo_feedback = set()
        for quote in self.rows("candidate_feedback"):
            key = (quote["vacancy_id"], quote["candidate_id"])
            self.assertIn(key, applicants)
            self.assertNotIn(key, respondents)
            respondents.add(key)
            v = vacancies[quote["vacancy_id"]]
            self.assertLessEqual(v["published_at"], quote["date"])
            self.assertLessEqual(quote["date"], v["closed_at"] or AS_OF.isoformat())
            self.assertIn(quote["stage"], {"отклик", "скрининг", "интервью", "оффер"})
            self.assertIn(int(quote["rating"]), range(1, 6))
            self.assertRegex(quote["text"], "[А-Яа-яЁё]")
            if v["company_id"] == "c01":
                demo_feedback.add(v["vacancy_id"])
        self.assertGreater(len(demo_feedback), 0)
        self.assertLess(len(demo_feedback), sum(v["company_id"] == "c01" for v in vacancies.values()))
        truth = {r["vacancy_id"]: r for r in self.rows("ground_truth")}
        self.assertEqual(truth.keys(), vacancies.keys())
        self.assertIn("withdrawn_requisition", truth["v0018"]["injected_problems"])
        self.assertIn("insufficient_exposure_data", truth["v0017"]["injected_problems"])
        self.assertLess(json.loads(truth["v0016"]["realized_signals"])["views_vs_simulated_baseline"], 0.45)
        self.assertNotIn("????", (self.output / "README.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
