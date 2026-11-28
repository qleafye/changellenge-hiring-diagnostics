"""Point-in-time diagnostics from employer-visible records. Standard library only."""
from __future__ import annotations

import argparse
import csv
import json
import math
import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from pathlib import Path
from statistics import median, quantiles

from applicant_examples import minimum_experience_years
from responsibility import percent, route

ROOT = Path(__file__).resolve().parent
AS_OF = date(2026, 11, 28)
GRADES = {"intern": 0, "junior": 1, "middle": 2, "senior": 3}
EXPERIENCE = {"intern": (0, 0), "junior": (0, 2), "middle": (2, 5), "senior": (5, 12)}
WEEK = timedelta(days=7)
STAGES = {"views": None, "applies": "applied", "invites": "invited",
          "interviews": "interviewed", "offers": "offered", "hires": "hired"}


def records(folder: Path, name: str):
    with (folder / (name + ".csv")).open(encoding="utf-8-sig", newline="") as stream:
        yield from csv.DictReader(stream)


def ratio(a, b):
    return a / b if b else None


def observed_median(values):
    return median(values) if values else None


def number(value):
    return float(value) if value not in ("", None) else None


def profile_bucket(candidate, vacancy):
    if not candidate or candidate.get("grade") not in GRADES or vacancy["grade"] not in EXPERIENCE:
        return None
    if not candidate.get("role") or number(candidate.get("experience_years")) is None:
        return None
    if candidate["role"] != vacancy["role"]:
        return "other"
    grade, target = GRADES[candidate["grade"]], GRADES[vacancy["grade"]]
    years = float(candidate["experience_years"])
    low, high = EXPERIENCE[vacancy["grade"]]
    if grade > target or (grade == target and years > high):
        return "over"
    if grade < target or (grade == target and years < low):
        return "under"
    return "relevant"


@dataclass
class Observation:
    row: dict
    age: int
    coverage: float
    funnel: dict
    values: dict
    bases: dict
    numerators: dict
    profile: dict
    quality: dict


# Minimum observed denominators are symmetric for the target and every market peer.
MINIMUM = {"views_per_day": 7, "view_to_apply": 80, "share_relevant": 12,
           "apply_to_invite": 12, "relevant_invite_rate": 12,
           "screening_quality_gap": 12,
           "median_hours_to_first_action": 8, "share_unprocessed_7d": 10,
           "offer_accept": 4, "salary_midpoint": 1, "remote_share": 1,
           "share_status_known": 8, "share_salary_above_range": 10}
TRAFFIC = {"impressions_per_day": 7, "linked_ctr": 80, "opportunities_per_day": 7,
           "delivery_rate": 80, "serving_error_rate": 80}
MINIMUM.update(TRAFFIC)
TRANSITIONS = {
    "invite_to_interview": ("invited", "interviewed", 21),
    "interview_to_offer": ("interviewed", "offered", 7),
    "offer_to_hire": ("offered", "hired", 7),
}
for transition in TRANSITIONS:
    MINIMUM[transition] = 8
    MINIMUM[transition + "_days"] = 5


METRIC_DEFINITION = {
    "opportunities_per_day": "Сколько раз в день вакансия могла попасть в поиск или рекомендации. Для среднего учитываются дни, когда измерены оба источника.",
    "impressions_per_day": "Фактические показы в поиске и рекомендациях за дни с данными обоих источников / число таких дней.",
    "linked_ctr": "Переходы из поиска и рекомендаций / показы за те же дни и источники. Прямые просмотры считаются отдельно.",
    "delivery_rate": "Фактические показы / возможности показа за одни и те же дни в поиске и рекомендациях.",
    "serving_error_rate": "Ошибки при показе / возможности показа за одни и те же дни в поиске и рекомендациях.",
    "views_per_day": "Все измеренные просмотры страницы / число дней с измеренными просмотрами.",
    "view_to_apply": "Отклики, поступившие в дни с измеренными просмотрами, / все просмотры страницы за эти дни. Просмотр и отклик не связаны на уровне человека.",
    "apply_to_invite": "Приглашения за семь суток с подачи / отклики, для которых прошли полные семь суток.",
    "share_unprocessed_7d": "Отклики без приглашения или отказа на скрининге за семь суток / все отклики, для которых прошли полные семь суток.",
    "median_hours_to_first_action": "Медиана часов от подачи до первого зарегистрированного действия среди откликов с такой отметкой.",
    "offer_accept": "Наймы / сумма наймов и отказов от предложения. Учитываются зарегистрированные решения по предложениям.",
    "share_relevant": "Совпадения по профессии, уровню и типичному стажу уровня / отклики, у которых заполнены все три признака. Явный минимум из объявления проверяется отдельно.",
    "share_salary_above_range": "Отклики с ожиданием выше верхней границы / отклики с известными ожиданием и границей.",
    "share_status_known": "Отклики с известным статусом / все отклики за период.",
    "salary_midpoint": "Полусумма опубликованных нижней и верхней границ зарплаты, рублей в месяц.",
    "remote_share": "Для одной вакансии с известным форматом: 1 при полностью удалённой работе, иначе 0. Для аналогов — доля таких вакансий.",
    "relevant_invite_rate": "Приглашения / приглашения и отказы на скрининге среди резюме с совпавшими профессией, уровнем и стажем.",
    "screening_quality_gap": "Доля приглашений при оценке оформления 4–5 минус доля при оценке до 3 среди рассмотренных совпадающих профилей. Отрицательная разница для этого сигнала принимается равной нулю.",
}
TRANSITION_LABELS = {"invite_to_interview": ("приглашения", "интервью"),
                     "interview_to_offer": ("интервью", "предложения"),
                     "offer_to_hire": ("предложения", "найма")}
for key, (before, after) in TRANSITION_LABELS.items():
    horizon = TRANSITIONS[key][2]
    window = "21 день" if horizon == 21 else "7 дней"
    METRIC_DEFINITION[key] = (f"Переходы от {before} до {after} в пределах окна / исходные события с полным окном "
                              f"наблюдения. Длительность окна — {window}. Учитываются отклики с известным статусом.")
    METRIC_DEFINITION[key + "_days"] = f"Медиана дней от {before} до {after} среди зарегистрированных пар событий одного отклика."


def metric_sources(metric):
    if metric in TRAFFIC:
        return ["vacancy_traffic_daily.csv"]
    if metric == "views_per_day":
        return ["vacancy_daily.csv"]
    if metric == "view_to_apply":
        return ["vacancy_daily.csv", "applications.csv"]
    if metric in {"remote_share", "salary_midpoint"}:
        return ["vacancies.csv"]
    if metric in {"median_hours_to_first_action", "share_status_known"}:
        return ["applications.csv"]
    if metric in {"share_relevant", "share_salary_above_range", "relevant_invite_rate", "screening_quality_gap"}:
        sources = ["vacancies.csv", "applications.csv", "candidates.csv"]
        if metric in {"relevant_invite_rate", "screening_quality_gap"}:
            sources.append("application_events.csv")
        return sources
    return ["applications.csv", "application_events.csv"]


def traffic_metrics(rows, start, end, demand, view_days=()):
    # Each ratio uses counters from the same source and day. Compare days with both list surfaces.
    by_day = defaultdict(dict)
    for day, source, opp, impressions, linked, direct, errors in rows:
        if start <= day <= end:
            by_day[day][source] = (opp, impressions, linked, direct, errors)
    sums, bases, counts, recent = Counter(), Counter(), Counter(), Counter()
    source_totals = defaultdict(Counter)
    linked_days, direct_days = set(), set()
    for day, sources in by_day.items():
        for source, counters in sources.items():
            for name, value in zip(("eligible_opportunities", "impressions", "linked_views", "direct_views", "serving_errors"), counters):
                if value is not None:
                    source_totals[source][name] += value
                    source_totals[source][name + "_days"] += 1
        if "direct" in sources and sources["direct"][3] is not None:
            sums["direct_views"] += sources["direct"][3]
            counts["direct_views"] += 1
            direct_days.add(day)
        surfaces = [sources.get(s, (None,) * 5) for s in ("search", "recommendation")]
        for metric, numerator, denominator in (
                ("impressions_per_day", 1, None), ("opportunities_per_day", 0, None),
                ("linked_ctr", 2, 1), ("delivery_rate", 1, 0), ("serving_error_rate", 4, 0)):
            if any(s[numerator] is None or (denominator is not None and s[denominator] is None) for s in surfaces):
                continue
            base = sum(s[denominator] for s in surfaces) if denominator is not None else 1
            sums[metric] += sum(s[numerator] for s in surfaces)
            counts[metric] += 1
            if metric == "linked_ctr":
                linked_days.add(day)
            bases[metric] += base
            if (end - day).days < 14:
                key = metric if (end - day).days < 7 else "prior_" + metric
                recent[key] += base
                recent[key + "_days"] += 1
                recent[key + "_count"] += sum(s[numerator] for s in surfaces)
    age = (end - start).days + 1
    rates = {k: ratio(sums[k], bases[k]) for k in TRAFFIC}
    funnel = {name: sums[key] if counts[key] else None for name, key in (
        ("impressions", "impressions_per_day"), ("linked_views", "linked_ctr"), ("direct_views", "direct_views"))}
    def segment_sessions(first, last):
        observed = [sum(demand[d].values()) for i in range((last-first).days + 1)
                    if len(demand.get(d := first + timedelta(days=i), {})) == 2]
        return observed_median(observed), len(observed)
    current, current_n = segment_sessions(start, end)
    previous, previous_n = segment_sessions(start - timedelta(days=28), start - timedelta(days=1))
    quality = dict(view_sources_aligned=bool(linked_days) and set(view_days) == linked_days == direct_days,
                   traffic_observed_days={k: counts[k] for k in (*TRAFFIC, "direct_views")},
                   traffic_numerators={k: sums[k] if counts[k] else None for k in TRAFFIC},
                   traffic_coverage={k: counts[k] / age for k in TRAFFIC},
                   traffic_sources={k: dict(v) for k, v in source_totals.items()},
                   recent_traffic=dict(recent), segment_sessions=current, previous_segment_sessions=previous,
                   segment_days=current_n, previous_segment_days=previous_n)
    return rates, {k: bases[k] for k in TRAFFIC}, funnel, quality


def observe(row, as_of, exposure, applications, candidates, events, traffic=(), demand=None):
    start = date.fromisoformat(row["published_at"][:10])
    closure = row.get("closed_at", "")[:10]
    end = min(as_of, date.fromisoformat(closure)) if closure else as_of
    end_time = datetime.combine(end, time.max)
    age = (end - start).days + 1
    days = {day: int(value) for day, value in exposure.items()
            if start <= day <= end and value != ""}
    coverage = len(days) / age
    counts = Counter()
    buckets = Counter()
    observed_salaries = []
    required_years = minimum_experience_years(row.get("description", ""))
    explicit_experience = ({"minimum_years": required_years, "observed": 0, "meets": 0,
                            "profile_observed": 0, "profile_meets": 0} if required_years is not None else None)
    stack = re.search(r"(?:^|[.!?]\s+)Стек:\s*([^.!?]+)", row.get("description", ""))
    advertised_skills = re.split(r",\s*|\s+и\s+", stack[1]) if stack else []
    skill_mentions = Counter()
    skills_observed = 0
    screening_groups = defaultdict(Counter)
    response_hours = []
    mature = timely = invited_week = relevant_decisions = relevant_invites = 0
    mature_without_action = 0
    known = post_known = post_invited = matched_applies = 0
    outcomes = Counter()
    mature_stage = Counter()
    converted_stage = Counter()
    duration_days = defaultdict(list)
    waiting_candidates = set()
    reason_counts = Counter()
    for app in applications:
        at = datetime.fromisoformat(app["applied_at"])
        if not start <= at.date() <= end:
            continue
        counts["applied"] += 1
        matched_applies += at.date() in days
        history = {kind: stamp for kind, stamp in events.get(app["application_id"], {}).items()
                   if at <= stamp <= end_time}
        is_known = app["status_is_known"].lower() in {"true", "1"}
        reason = app.get("withdrawn_reason")
        if reason and is_known and ("offer_declined" in history or "withdrawn" in history):
            reason_counts[("offer_declined" if "offer_declined" in history else "withdrawn", reason)] += 1
        for kind in history:
            if kind != "applied":
                counts[kind] += 1
        for metric, (before, after, horizon) in TRANSITIONS.items():
            entry, advance = history.get(before), history.get(after)
            if entry is None:
                continue
            window = timedelta(days=horizon)
            if advance is not None and advance >= entry:
                duration_days[metric].append((advance - entry).total_seconds() / 86400)
            if is_known and end_time - entry >= window:
                mature_stage[metric] += 1
                converted_stage[metric] += advance is not None and entry <= advance <= entry + window
        known += is_known
        if "invited" in history:
            post_invited += 1
            post_known += is_known
        person = candidates.get(app["candidate_id"])
        bucket = profile_bucket(person, row)
        if bucket:
            buckets[bucket] += 1
        if explicit_experience is not None and person:
            years = number(person.get("experience_years"))
            if years is not None:
                meets = years >= required_years
                explicit_experience["observed"] += 1
                explicit_experience["meets"] += meets
                if person.get("role") == row["role"] and person.get("grade") == row["grade"]:
                    explicit_experience["profile_observed"] += 1
                    explicit_experience["profile_meets"] += meets
        if person and row.get("salary_to") and person.get("expected_salary"):
            observed_salaries.append(float(person["expected_salary"]) > float(row["salary_to"]))
        if advertised_skills and person and person.get("skills"):
            listed = {s.strip().casefold() for s in person["skills"].split(";")}
            skills_observed += 1
            skill_mentions.update(s for s in advertised_skills if s.casefold() in listed)
        first_at = datetime.fromisoformat(app["first_hr_action_at"]) if app.get("first_hr_action_at") else None
        has_action = first_at is not None and at <= first_at <= end_time
        if has_action:
            response_hours.append((first_at - at).total_seconds() / 3600)
        decision = history.get("invited") or history.get("rejected_screening")
        if end_time - at >= WEEK:
            mature += 1
            mature_without_action += not has_action
            if (row["status"] == "open" and is_known and app.get("status") in {"new", "viewed"}
                    and not (history.keys() - {"viewed_by_hr", "applied"})):
                waiting_candidates.add(app["candidate_id"])
            if decision is not None and decision <= at + WEEK:
                timely += 1
                invited_week += "invited" in history
        if bucket == "relevant" and decision:
            relevant_decisions += 1
            relevant_invites += "invited" in history
            quality = number(person.get("resume_quality"))
            if quality is not None:
                group = screening_groups["high" if quality >= 4 else "other"]
                group["decisions"] += 1
                group["invites"] += "invited" in history
        for kind in ("hired", "offer_declined"):
            if kind in history:
                outcomes[kind] += 1
    n = counts["applied"]
    displayed = sum(days.values())
    profiles = buckets.total()
    decided = outcomes.total()
    salary_bounds = (number(row.get("salary_from")), number(row.get("salary_to")))
    midpoint = sum(salary_bounds) / 2 if None not in salary_bounds else None
    backlog = ratio(mature - timely, mature)
    actual = {
        "views_per_day": ratio(displayed, len(days)), "view_to_apply": ratio(matched_applies, displayed),
        "share_relevant": ratio(buckets["relevant"], profiles), "apply_to_invite": ratio(invited_week, mature),
        "relevant_invite_rate": ratio(relevant_invites, relevant_decisions),
        "median_hours_to_first_action": observed_median(response_hours), "share_unprocessed_7d": backlog,
        "offer_accept": ratio(outcomes["hired"], decided), "salary_midpoint": midpoint,
        "remote_share": float(row["remote"] == "remote") if row.get("remote") else None,
        "share_status_known": ratio(known, n),
        "share_salary_above_range": ratio(sum(observed_salaries), len(observed_salaries)),
    }
    high, other = screening_groups["high"], screening_groups["other"]
    high_rate = ratio(high["invites"], high["decisions"])
    other_rate = ratio(other["invites"], other["decisions"])
    actual["screening_quality_gap"] = (max(0, high_rate - other_rate)
                                      if high_rate is not None and other_rate is not None else None)
    bases = {"views_per_day": len(days), "view_to_apply": displayed, "share_relevant": profiles,
             "apply_to_invite": mature, "relevant_invite_rate": relevant_decisions,
             "median_hours_to_first_action": len(response_hours), "share_unprocessed_7d": mature,
             "offer_accept": decided, "salary_midpoint": int(midpoint is not None),
             "remote_share": int(actual["remote_share"] is not None),
             "share_status_known": n, "share_salary_above_range": len(observed_salaries)}
    bases["screening_quality_gap"] = other["decisions"]
    numerators = {"views_per_day": displayed if days else None, "view_to_apply": matched_applies if days else None,
                  "apply_to_invite": invited_week, "share_unprocessed_7d": mature - timely,
                  "share_relevant": buckets["relevant"], "relevant_invite_rate": relevant_invites,
                  "offer_accept": outcomes["hired"], "share_status_known": known,
                  "share_salary_above_range": sum(observed_salaries), "remote_share": actual["remote_share"]}
    for metric in TRANSITIONS:
        actual[metric] = ratio(converted_stage[metric], mature_stage[metric])
        bases[metric] = mature_stage[metric]
        numerators[metric] = converted_stage[metric]
        actual[metric + "_days"] = observed_median(duration_days[metric])
        bases[metric + "_days"] = len(duration_days[metric])
    profile = {key: actual[key] for key in ("share_relevant", "share_salary_above_range",
               "share_unprocessed_7d", "median_hours_to_first_action", "share_status_known")}
    profile.update(n_applies=n, share_overqualified=ratio(buckets["over"], profiles),
                   share_underqualified=ratio(buckets["under"], profiles),
                   share_other_role=ratio(buckets["other"], profiles))
    funnel = {stage: counts[kind] if kind else displayed for stage, kind in STAGES.items()}
    if not days:
        funnel["views"] = None
    funnel.update(rejects_by_company=counts["rejected_screening"] + counts["rejected_interview"],
                  rejects_by_candidate=counts["withdrawn"] + counts["offer_declined"],
                  rejected_screening=counts["rejected_screening"], rejected_interview=counts["rejected_interview"],
                  withdrawn=counts["withdrawn"], offer_declined=counts["offer_declined"])
    quality = {"days_observed": len(days), "applies_with_views": matched_applies,
               "post_invite_status_coverage": ratio(post_known, post_invited),
               "observed_offer_decisions": decided, "responses_observed": len(response_hours),
               "applications_without_action": n - len(response_hours),
               "mature_without_action": mature_without_action, "first_action_coverage": ratio(len(response_hours), n),
               "mature_applications": mature, "mature_without_timely_decision": mature - timely,
               "profile_counts": {**{k: buckets[k] for k in ("relevant", "over", "under", "other")},
                                  "unknown": n - profiles},
               "salary_above_range_count": sum(observed_salaries), "explicit_experience": explicit_experience,
               "skills_observed": skills_observed,
               "advertised_skill_mentions": {s: skill_mentions[s] for s in advertised_skills}}
    quality["screening_subgroups"] = {name: {"decisions": group["decisions"], "invites": group["invites"]}
                                      for name, group in (("high", high), ("other", other))}
    rates, traffic_bases, traffic_funnel, traffic_quality = traffic_metrics(traffic, start, end, demand or {}, days)
    actual.update(rates)
    bases.update(traffic_bases)
    numerators.update(traffic_quality.pop("traffic_numerators"))
    funnel.update(traffic_funnel)
    quality.update(traffic_quality, observed_waiting_candidates=len(waiting_candidates) if row["status"] == "open" and known else None,
                   withdrawal_reasons={stage: {r: n for (s, r), n in reason_counts.items() if s == stage}
                                       for stage in ("withdrawn", "offer_declined")},
                   recent_view_days=sum((end - d).days < 7 for d in days),
                   recent_views=sum(v for d, v in days.items() if (end - d).days < 7),
                   prior_view_days=sum(7 <= (end - d).days < 14 for d in days),
                   prior_views=sum(v for d, v in days.items() if 7 <= (end - d).days < 14))
    return Observation(row, age, coverage, funnel, actual, bases, numerators, profile, quality)


def load_observations(folder: Path, as_of: date):
    traffic = defaultdict(list)
    demand = defaultdict(lambda: defaultdict(dict))
    if (folder / "vacancy_traffic_daily.csv").exists():
        for r in records(folder, "vacancy_traffic_daily"):
            counts = (int(r[k]) if r[k] != "" else None for k in
                      ("eligible_opportunities", "impressions", "linked_views", "direct_views", "serving_errors"))
            traffic[r["vacancy_id"]].append((date.fromisoformat(r["date"]), r["source"], *counts))
    if (folder / "market_demand_daily.csv").exists():
        for r in records(folder, "market_demand_daily"):
            if r["sessions"] != "":
                demand[r["role"], r["grade"], r["city"]][date.fromisoformat(r["date"])][r["source"]] = int(r["sessions"])
    applicants = defaultdict(list)
    for app in records(folder, "applications"):
        applicants[app["vacancy_id"]].append(app)
    events = defaultdict(dict)
    for event in records(folder, "application_events"):
        events[event["application_id"]][event["event_type"]] = datetime.fromisoformat(event["event_at"])
    exposure = defaultdict(dict)
    for item in records(folder, "vacancy_daily"):
        exposure[item["vacancy_id"]][date.fromisoformat(item["date"])] = item["views"]
    candidates = {c["candidate_id"]: c for c in records(folder, "candidates")}
    result = []
    for row in records(folder, "vacancies"):
        if date.fromisoformat(row["published_at"][:10]) > as_of:
            continue
        if row.get("closed_at") and row["closed_at"][:10] > as_of.isoformat():
            row.update(closed_at="", status="open")
        key = row["vacancy_id"]
        result.append(observe(row, as_of, exposure[key], applicants[key], candidates, events, traffic.pop(key, []),
                              demand[row["role"], row["grade"], row["city"]]))
    return result


def eligible(obs, metric):
    if obs.values[metric] is None or obs.bases[metric] < MINIMUM[metric]:
        return False
    if metric in {"views_per_day", "view_to_apply"}:
        return obs.age >= 7 and obs.coverage >= 0.75
    if metric in TRAFFIC:
        return obs.age >= 7 and obs.quality["traffic_coverage"][metric] >= 0.75
    if metric == "offer_accept" or metric.removesuffix("_days") in TRANSITIONS:
        return (obs.quality["post_invite_status_coverage"] or 0) >= 0.70
    if metric == "share_relevant":
        return obs.bases[metric] >= 0.75 * obs.funnel["applies"]
    if metric == "screening_quality_gap":
        return obs.quality["screening_subgroups"]["high"]["decisions"] >= 8
    return True


class Market:
    """Index observable and sufficiently measured peers for each metric once."""
    def __init__(self, observations):
        self.groups = defaultdict(list)
        self.cache = {}
        for obs in observations:
            if obs.row["status"] == "withdrawn":
                continue
            for metric in MINIMUM:
                if eligible(obs, metric):
                    for fields in self.segments(metric):
                        key = (metric, fields, tuple(obs.row[k] for k in fields))
                        for age in (None, self.age_band(obs.age)):
                            self.groups[key, age].append((obs.row["company_id"], obs.values[metric]))

    @staticmethod
    def age_band(age):
        if age <= 14:
            return "до 14 дней"
        return "15–45 дней" if age <= 45 else "более 45 дней"

    @staticmethod
    def segments(metric):
        exact = ("role", "grade", "city")
        if metric == "salary_midpoint":
            return [exact]  # RUB salaries cannot be pooled across cities or grades.
        if metric in TRAFFIC or metric in {"views_per_day", "view_to_apply"}:
            return [exact + ("remote",), exact]
        if metric == "remote_share":
            return [("role", "city"), ("role",)]
        return [exact + ("remote",), exact, ("role", "grade"), ("role",)]

    def comparison(self, obs, metric):
        company = obs.row["company_id"]
        fallback = None
        segments = self.segments(metric)
        band = self.age_band(obs.age)
        if metric in {"salary_midpoint", "remote_share"}:
            samples = [(fields, None) for fields in segments]
        elif metric in TRAFFIC or metric in {"views_per_day", "view_to_apply"}:
            samples = [(fields, band) for fields in segments]
        else:
            # Preserve city and publication age before relaxing format for process/profile comparisons.
            samples = [(fields, age) for age in (band, None) for fields in segments[:2]]
            samples.extend((fields, age) for fields in segments[2:] for age in (band, None))
        for fields, age in samples:
            values = tuple(obs.row[k] for k in fields)
            group_key = ((metric, fields, values), age)
            key = (company, group_key)
            if key not in self.cache:
                peers = [(co, value) for co, value in self.groups[group_key] if co != company]
                companies = len({co for co, value in peers})
                required = 4 if metric == "salary_midpoint" else 8
                sample = [v for co, v in peers]
                value = None
                if len(sample) >= required and companies >= 3:
                    value = sum(sample) / len(sample) if metric == "remote_share" else median(sample)
                segment = " · ".join(values + (age or "все сроки публикации",))
                extra = {}
                if metric == "share_unprocessed_7d" and value is not None:
                    lower, _, upper = quantiles(sample, n=4, method="inclusive")
                    extra = {"benchmark_zero_count": sample.count(0), "benchmark_p25": rounded(lower),
                             "benchmark_p75": rounded(upper)}
                self.cache[key] = value, len(sample), companies, segment, extra
            result = (*self.cache[key], fields, age)
            if result[0] is not None:
                if result[1] >= 30 and result[2] >= 10:
                    return result
                if fallback is None:
                    fallback = result
        return fallback or result

    def benchmark(self, obs, metric):
        return self.comparison(obs, metric)[:4]


@dataclass(frozen=True)
class Rule:
    category: str
    stage: str
    label: str
    unit: str


RULES = {
    "opportunities_per_day": Rule("visibility", "Возможности показа", "Возможности показа в поиске и рекомендациях за день", "возможностей показа"),
    "impressions_per_day": Rule("visibility", "Показы в выдаче", "Показы за день", "показов"),
    "linked_ctr": Rule("visibility", "Показы → просмотры", "CTR поисковой выдачи и рекомендаций", "переходов"),
    "views_per_day": Rule("visibility", "Просмотры вакансии", "Просмотры за день", "просмотров"),
    "view_to_apply": Rule("attraction", "Просмотры → отклики", "Отношение откликов к просмотрам", "откликов"),
    "share_relevant": Rule("profile", "Отклики → профиль", "Доля резюме с нужными профессией, уровнем и опытом", "совпадающих профилей"),
    "median_hours_to_first_action": Rule("process", "Отклики → первый разбор", "Медиана часов до первого действия", "часов разницы медиан"),
    "share_unprocessed_7d": Rule("process", "Отклики → решение за 7 дней", "Без решения в кабинете за неделю", "решений"),
    "relevant_invite_rate": Rule("process", "Скрининг → приглашение", "Доля приглашений среди рассмотренных совпадающих профилей", "приглашений"),
    "screening_quality_gap": Rule("process", "Скрининг → приглашение", "Разница долей приглашений по оформлению резюме", "приглашений"),
    "offer_accept": Rule("process", "Офферы → наймы", "Принятие офферов с известным решением", "принятых офферов"),
    "invite_to_interview": Rule("process", "Приглашения → интервью", "Интервью за 21 день после приглашения", "интервью"),
    "interview_to_offer": Rule("process", "Интервью → офферы", "Офферы за неделю после интервью", "офферов"),
}

HEADLINES = {
    "opportunities_per_day": "В сегменте мало возможностей показать вакансию",
    "impressions_per_day": "Мало показов в поиске и рекомендациях",
    "linked_ctr": "Показанные карточки редко открывают",
    "views_per_day": "Вакансию просматривают реже похожих объявлений",
    "view_to_apply": "На каждые 100 просмотров приходится мало откликов",
    "share_relevant": "Мало резюме с нужными профессией, уровнем и опытом",
    "median_hours_to_first_action": "Первый разбор отклика в кабинете запаздывает",
    "share_unprocessed_7d": "Решение за первую неделю редко фиксируют в кабинете",
    "relevant_invite_rate": "Кандидатов с совпадающим профилем редко приглашают",
    "screening_quality_gap": "Доля приглашений различается по оформлению резюме",
    "offer_accept": "Мало принятых офферов среди известных решений",
    "invite_to_interview": "После приглашения редко фиксируют интервью за 21 день",
    "interview_to_offer": "После интервью редко фиксируют оффер за неделю",
}

HISTORICAL_HEADLINES = {
    "opportunities_per_day": "В период публикации было мало возможностей показать вакансию",
    "impressions_per_day": "Вакансию редко показывали в поиске и рекомендациях",
    "linked_ctr": "Показанную карточку редко открывали",
    "views_per_day": "Вакансию просматривали реже похожих объявлений",
    "view_to_apply": "На 100 просмотров приходилось мало откликов",
    "share_relevant": "Редко совпадали роль, уровень и опыт в резюме",
    "median_hours_to_first_action": "Первое действие регистрировали позже, чем у аналогов",
    "share_unprocessed_7d": "Решение за первую неделю редко фиксировали в кабинете",
    "relevant_invite_rate": "Кандидатов с совпадающим профилем редко приглашали",
    "screening_quality_gap": "Доли приглашений различались по оформлению резюме",
    "offer_accept": "Среди известных решений было мало принятых офферов",
    "invite_to_interview": "После приглашения редко фиксировали интервью за 21 день",
    "interview_to_offer": "После интервью редко фиксировали оффер за неделю",
}


def fmt(metric, value):
    if metric == "screening_quality_gap":
        return f"{value * 100:.0f} п. п."
    if metric in {"opportunities_per_day", "impressions_per_day", "views_per_day", "median_hours_to_first_action"}:
        return f"{value:.1f}".replace(".", ",")
    return f"{value * 100:.0f} %"


def attraction_context(obs, bench):
    row, value = obs.row, obs.values
    result = []
    market_salary = bench["salary_midpoint"]
    if market_salary and value["salary_midpoint"] and value["salary_midpoint"] < 0.86 * market_salary:
        gap = (1 - value["salary_midpoint"] / market_salary) * 100
        result.append(("salary", f"Середина вилки ниже медианы сегмента на {gap:.0f} %.",
                       "Уточните у кандидатов, повлияла ли вилка на решение откликнуться."))
    if row.get("remote") == "office" and (bench["remote_share"] or 0) >= 0.45:
        result.append(("office", f"Вакансия офисная. У {bench['remote_share']:.0%} сопоставимых вакансий возможна полностью удалённая работа.",
                       "Проверьте возможность гибридного формата и явно укажите число офисных дней."))
    if row.get("mentions_stack") == "false" and row.get("mentions_remote") == "false":
        result.append(("description", "В тексте не указаны инструменты и формат работы.",
                       "Укажите рабочие инструменты и формат работы."))
    description = row.get("description", "").lower()
    if row.get("grade") == "junior" and "от 3 лет" in description:
        result.append(("experience", "Для начинающего специалиста указан опыт от трёх лет. Это может ограничивать число откликов.",
                       "Уточните у руководителя, обязательны ли три года опыта для начинающего специалиста."))
    return result


def strength(metric, actual, peer, contextual):
    """Return a unitless signal magnitude. 1 crosses watch, 1.5 crosses problem."""
    if metric == "median_hours_to_first_action":
        return min(actual / 36, max(0, actual - peer) / max(18, peer))
    if metric == "share_unprocessed_7d":
        return min(actual / 0.16, max(0, actual - peer) / 0.15)
    if metric == "screening_quality_gap":
        return max(0, actual - peer) / 0.25
    if not peer:
        return 0
    gap = max(0, 1 - actual / peer)
    if metric in {"opportunities_per_day", "impressions_per_day", "linked_ctr", "views_per_day"}:
        return gap / 0.32
    if metric == "view_to_apply":
        return gap / (0.17 if contextual else 0.28)
    if metric == "share_relevant":
        return min(gap / 0.30, max(0, peer - actual) / 0.14)
    if metric == "relevant_invite_rate":
        return min(gap / 0.42, max(0, peer - actual) / 0.18)
    return min(gap / 0.45, max(0, peer - actual) / 0.20)


def rounded(value):
    return round(value, 5) if value is not None else None


def project_week(obs, metric, benchmark):
    """Conditional benchmark scenario using complete observed inflow from the latest week."""
    if obs.row["status"] != "open" or obs.age < 14 or metric is None:
        return None, None
    q = obs.quality
    recent = q["recent_traffic"]
    if metric == "linked_ctr" and recent.get("linked_ctr_days") == 7:
        base, label = recent["linked_ctr"], "показов с учётом переходов"
        prior = recent.get("prior_linked_ctr") if recent.get("prior_linked_ctr_days") == 7 else None
    elif metric == "view_to_apply" and q["recent_view_days"] == 7:
        base, label = q["recent_views"], "просмотров"
        prior = q["prior_views"] if q["prior_view_days"] == 7 else None
    elif metric in {"impressions_per_day", "views_per_day"}:
        days = recent.get("impressions_per_day_days", 0) if metric == "impressions_per_day" else q["recent_view_days"]
        if days != 7:
            return None, None
        base, label = 7, "активных дней"
        if metric == "impressions_per_day":
            if recent.get("prior_impressions_per_day_days") != 7:
                return None, None
            traffic, prior = recent["impressions_per_day_count"], recent.get("prior_impressions_per_day_count")
        else:
            traffic, prior = q["recent_views"], q["prior_views"] if q["prior_view_days"] == 7 else None
    else:
        return None, None
    volume = traffic if metric in {"impressions_per_day", "views_per_day"} else base
    if base < MINIMUM[metric] or not prior or not 0.75 <= volume / prior <= 1.25:
        return None, None
    gap = max(0, benchmark[metric] - obs.values[metric])
    return round(gap * base, 1), (f"Если сохранятся условия и объём последней недели ({base} {label}) "
                                  "и показатель достигнет медианы аналогов.")


def diagnose(obs, market, as_of):
    row, actual = obs.row, obs.values
    period = {"period_start": row["published_at"][:10], "period_end": (row.get("closed_at") or as_of.isoformat())[:10]}
    bench, details = {}, {}
    for metric in MINIMUM:
        peer, count, companies, segment, extra, fields, age = market.comparison(obs, metric)
        expanded = [k for k in market.segments(metric)[0] if k not in fields]
        if age is None and metric not in {"salary_midpoint", "remote_share"}:
            expanded.append("age")
        bench[metric] = peer
        maturity_days = TRANSITIONS[metric][2] if metric in TRANSITIONS else (
            7 if metric in {"apply_to_invite", "share_unprocessed_7d"} else None)
        details[metric] = {"numerator": obs.numerators.get(metric), "denominator": obs.bases[metric],
                           "value": rounded(actual[metric]), "definition": METRIC_DEFINITION[metric],
                           "sources": metric_sources(metric), "maturity_days": maturity_days, **period,
                           "benchmark_sample_size": count,
                           "benchmark_company_count": companies, "benchmark_segment": segment,
                           "benchmark_expanded_dimensions": expanded, **extra,
                           "benchmark_reliability": "insufficient" if peer is None else "standard"
                           if count >= 30 and companies >= 10 else "limited",
                           "eligible": eligible(obs, metric) and peer is not None}
    for key in TRAFFIC:
        details[key]["coverage"] = rounded(obs.quality["traffic_coverage"][key])
        details[key]["observed_days"] = obs.quality["traffic_observed_days"][key]
    for key in ("views_per_day", "view_to_apply"):
        details[key]["observed_days"] = obs.quality["days_observed"]
    details["screening_quality_gap"]["groups"] = obs.quality["screening_subgroups"]
    funnel_transitions = {
        key: {field: details[key][field] for field in ("numerator", "denominator", "value", "definition",
                                                      "sources", "maturity_days", "period_start", "period_end", "observed_days")}
        for key in ("linked_ctr", "view_to_apply")
    }
    for key, before, after, definition in (
            ("apply_to_invite", "applies", "invites", "Отклики с приглашением / все отклики за период."),
            ("invite_to_interview", "invites", "interviews", "Отклики с интервью / отклики с приглашением за период."),
            ("interview_to_offer", "interviews", "offers", "Отклики с предложением / отклики с интервью за период."),
            ("offer_to_hire", "offers", "hires", "Зарегистрированные наймы / все предложения за период.")):
        numerator = obs.bases[key + "_days"] if key in TRANSITIONS else obs.funnel[after]
        denominator = obs.funnel[before]
        funnel_transitions[key] = {"numerator": numerator, "denominator": denominator,
                                  "value": rounded(ratio(numerator, denominator)), "definition": definition,
                                  "sources": metric_sources(key), "maturity_days": None, **period}
    context = attraction_context(obs, bench)
    signals = []
    limits = []
    for metric, rule in RULES.items():
        if not details[metric]["eligible"] or obs.age < 7:
            continue
        value, peer = actual[metric], bench[metric]
        if metric == "opportunities_per_day":
            q = obs.quality
            if (q["previous_segment_days"] < 14 or q["segment_days"] < max(7, obs.age * 0.75)
                    or not q["previous_segment_sessions"] or q["segment_sessions"] > 0.70 * q["previous_segment_sessions"]):
                continue
        score = strength(metric, value, peer, bool(context))
        if score < 1:
            continue
        # Small binomial cohorts can generate large gaps by chance.
        if metric == "screening_quality_gap":
            # Two independent cohorts. A conservative variance bound handles zero/all-invited groups.
            high_n = obs.quality["screening_subgroups"]["high"]["decisions"]
            stderr = math.sqrt(0.25 / high_n + 0.25 / obs.bases[metric])
            if abs(value - peer) < 2 * stderr:
                continue
        elif metric not in {"opportunities_per_day", "impressions_per_day", "views_per_day", "median_hours_to_first_action"}:
            n = obs.bases[metric]
            # Smooth the peer proportion near 0 and 1.
            p = (peer * n + 1) / (n + 2)
            z = abs(value - peer) / math.sqrt(p * (1 - p) / n)
            if z < 1.25:
                continue
            if z < 1.8:
                score = min(score, 1.49)
        evidence = f"{rule.label} — {fmt(metric, value)}, медиана рынка — {fmt(metric, peer)}."
        signals.append({"metric": metric, "category": rule.category, "strength": score, "evidence": evidence})
    # A measured loss of impressions or linked clicks identifies the upstream stage.
    if any(signal["metric"] in {"opportunities_per_day", "impressions_per_day", "linked_ctr"} for signal in signals):
        signals = [s for s in signals if s["metric"] != "views_per_day"]
    traffic_metrics_seen = {s["metric"] for s in signals} & TRAFFIC.keys()
    observed_failure = (traffic_metrics_seen and details["serving_error_rate"]["eligible"]
                        and actual["serving_error_rate"] >= max(0.08, bench["serving_error_rate"] + 0.05)
                        and details["delivery_rate"]["eligible"] and actual["delivery_rate"] < 0.72 * bench["delivery_rate"])
    signals.sort(key=lambda s: (not (observed_failure and s["metric"] in traffic_metrics_seen), -s["strength"]))
    enough = {key for key in RULES if details[key]["eligible"]}
    assessed = {RULES[key].category for key in enough}
    if obs.age < 7:
        limits.append(f"С публикации прошло {obs.age} дн. Для диагностики нужна полная неделя наблюдений.")
    if obs.coverage < 0.75:
        limits.append(f"Просмотры измерены в {obs.quality['days_observed']} из {obs.age} активных дней. Верх воронки не оценивается.")
    if obs.quality["mature_applications"] < MINIMUM["share_unprocessed_7d"]:
        limits.append("Для оценки просрочек нужно 10 откликов, у каждого из которых прошло полных семь суток.")
    if not details["offer_accept"]["eligible"]:
        limits.append("Для сравнения офферов нужны четыре известных решения, достаточное покрытие статусов и рыночная выборка.")
    post = obs.quality["post_invite_status_coverage"]
    if post is not None and post < 0.70:
        limits.append(f"После приглашения известны статусы {post:.0%} откликов. Поздние этапы видны частично.")
    if obs.bases["share_relevant"] < MINIMUM["share_relevant"]:
        limits.append("Для вывода о составе аудитории нужны 12 резюме с указанными профессией, уровнем и опытом.")
    if obs.quality["traffic_coverage"]["linked_ctr"] < 0.75:
        limits.append("Для CTR нужны связанные просмотры и показы поиска и рекомендаций за одни и те же дни.")
    if not enough:
        limits.append("Ни для одного этапа пока нет одновременно достаточной базы вакансии и сопоставимого рынка.")
    status = "normal" if obs.age >= 7 and obs.coverage >= 0.75 and len(assessed) >= 3 else "insufficient"
    metric = signals[0]["metric"] if signals else next((k for k in RULES if k in enough), "views_per_day")
    meta = details[metric]
    confidence = "low"
    evidence, hypotheses = [], []
    impact, unit, cat, stage, success = None, "", None, None, ""
    severity, priority = None, 0
    if signals:
        top = signals[0]
        rule = RULES[metric]
        cat, stage, success = rule.category, rule.stage, rule.label
        score = top["strength"]
        status = "problem" if score >= 1.5 else "attention"
        severity = "high" if score >= 2 else "medium" if status == "problem" else "low"
        confident = obs.bases[metric] >= 2 * MINIMUM[metric] and meta["benchmark_reliability"] == "standard"
        confidence = "high" if confident and status == "problem" else "medium" if confident or status == "problem" else "low"
        if meta["benchmark_reliability"] == "limited":
            confidence = "low"
            limits.append("Рыночная база меньше целевых 30 вакансий или 10 компаний. Уверенность в сравнении низкая.")
        evidence.append(top["evidence"])
        evidence.append(f"База показателя — {obs.bases[metric]}. В рыночной выборке {meta['benchmark_sample_size']} вакансий из {meta['benchmark_company_count']} компаний.")
        diff = abs(actual[metric] - bench[metric])
        if metric != "screening_quality_gap":
            impact = diff if metric == "median_hours_to_first_action" else diff * obs.bases[metric]
            impact, unit = round(impact, 1), rule.unit
        headline = (HEADLINES if row["status"] == "open" else HISTORICAL_HEADLINES)[metric]
        cause = f"{rule.label} — {fmt(metric, actual[metric])}, у аналогов — {fmt(metric, bench[metric])}".rstrip(".") + "."
        if metric == "screening_quality_gap":
            confidence = "low"
            high, other = (obs.quality["screening_subgroups"][k] for k in ("high", "other"))
            cause = (f"При оформлении на 4–5 баллов пригласили {high['invites']} из {high['decisions']}, "
                     f"при оценке до 3 баллов — {other['invites']} из {other['decisions']}. "
                     "Уверенность в причине низкая: навыки и задачи кандидатов могли различаться.")
            limits.append("Разница долей приглашений сама по себе не определяет, как оформление влияло на решение.")
        if metric == "median_hours_to_first_action":
            q = obs.quality
            cause = (f"Медиана до первого действия — {fmt(metric, actual[metric])} ч при ориентире "
                     f"{fmt(metric, bench[metric])} ч. В расчёт вошли только отклики с отметкой — "
                     f"{q['responses_observed']} из {obs.funnel['applies']} ({percent(q['first_action_coverage'], 1)}). "
                     f"Без отметки — {q['applications_without_action']}, из них возрастом от семи суток — {q['mature_without_action']}.")
            if q["observed_waiting_candidates"]:
                headline = f"В кабинете ждут решения семь суток или дольше: {q['observed_waiting_candidates']} чел."
        priority = round(min(100, 18 * min(score, 3) + 17 * min(1, obs.bases[metric] / (3 * MINIMUM[metric]))
                             + {"high": 16, "medium": 11, "low": 5}[confidence]
                             + (12 if row["status"] == "open" else 0)))
    elif status == "normal":
        headline = ("Показатели найма близки к ориентирам платформы" if row["status"] == "open"
                    else "За период публикации показатели были близки к ориентирам платформы")
        confidence = "medium" if any(details[k]["benchmark_reliability"] == "standard" for k in enough) else "low"
        evidence = [f"{RULES[k].label} — {fmt(k, actual[k])}, ориентир — {fmt(k, bench[k])}."
                    for k in RULES if k in enough][:3]
        cause = evidence[0] if evidence else f"Для сравнения доступны {len(enough)} показателей."
    else:
        headline = ("Для оценки нужна полная неделя публикации" if obs.age < 7 and row["status"] == "open"
                    else "За период наблюдения собрано мало данных")
        evidence = [f"Активных дней — {obs.age}, откликов — {obs.funnel['applies']}, зрелых откликов — {obs.quality['mature_applications']}."]
        cause = (f"Просмотры измерены за {obs.quality['days_observed']} из {obs.age} дней публикации. "
                 f"Зарегистрировано откликов — {obs.funnel['applies']}.")
    if metric == "median_hours_to_first_action" and signals:
        limits.append(f"Первый разбор зарегистрирован у {obs.bases[metric]} из {obs.funnel['applies']} откликов.")
    if row["status"] == "withdrawn":
        limits.append("Вакансию сняли. Причина снятия и вероятность найма неизвестны.")
    selected = metric if signals else None
    routing = route(obs, selected, bench, details, context, status)
    action = routing.pop("first_action")
    hypotheses = routing.pop("hypotheses")
    projection, basis = project_week(obs, selected, bench)
    if impact is not None:
        limits.append("Исторический разрыв рассчитан на той же базе при достижении медианы аналогов. Эффект действия не измерен.")
    if selected in TRAFFIC or selected == "views_per_day":
        cause = routing["responsibility_evidence"][0]
    if selected == "share_relevant":
        cause = (f"Совпали роль, уровень и опыт у {obs.quality['profile_counts']['relevant']} из "
                 f"{obs.bases[selected]} ({fmt(selected, actual[selected])}, у аналогов {fmt(selected, bench[selected])}). "
                 + routing["responsibility_evidence"][1])
    if status == "insufficient" or row["status"] != "open":
        priority = None
    return {**{k: row[k] for k in ("vacancy_id", "role", "grade", "city", "remote", "status", "published_at")},
            "description": row.get("description", ""),
            "closed_at": row.get("closed_at") or None, "salary_from": number(row.get("salary_from")),
            "positions": int(row["positions"]) if row.get("positions") else None,
            "salary_to": number(row.get("salary_to")), "age_days": obs.age, "diagnostic_status": status,
            "problem_category": cat, "problem_categories": list(dict.fromkeys(s["category"] for s in signals)),
            "affected_stage": stage, "severity": severity, "priority_score": priority,
            "signal_strength": rounded(signals[0]["strength"]) if signals else None,
            "evidence": evidence, "actual_metrics": {k: rounded(v) for k, v in actual.items()},
            "benchmark_metrics": {key: rounded(value) for key, value in bench.items()}, "metric_details": details, "benchmark_sample_size": meta["benchmark_sample_size"],
            "benchmark_company_count": meta["benchmark_company_count"], "benchmark_segment": meta["benchmark_segment"],
            "primary_metric": metric if signals else None, "hypotheses": hypotheses, "recommendation": action, **routing,
            "theoretical_gap": impact, "impact_unit": unit, "projected_effect_7d": projection,
            "projection_basis": basis, "action_effect": None,
            "candidates_needing_attention": obs.quality["observed_waiting_candidates"], "confidence_level": confidence,
            "data_coverage": rounded(obs.coverage), "limitations": limits, "success_metric": success,
            "ai_insights": None, "calculated_at": as_of.isoformat(), "headline": headline,
            "short_problem": headline.rstrip(".") + ".", "cause_with_evidence": cause, "next_action": action,
            "funnel": obs.funnel, "funnel_transitions": funnel_transitions,
            "profile": {k: rounded(v) for k, v in obs.profile.items()},
            "quality": obs.quality, "secondary_signals": [{k: s[k] for k in ("category", "metric", "evidence")}
                                                         for s in signals[1:]]}


def build_dashboard(folder: Path, company_id: str, as_of: date):
    if as_of != AS_OF:
        raise ValueError(f"Status coverage is available only for the snapshot {AS_OF}")
    observations = load_observations(folder, as_of)
    market = Market(observations)
    companies = {co["company_id"]: co["name"] for co in records(folder, "companies")}
    if company_id not in companies:
        raise ValueError(f"Unknown company_id {company_id}")
    vacancies = [diagnose(obs, market, as_of) for obs in observations if obs.row["company_id"] == company_id]
    from applicant_examples import attach_examples
    from feedback import attach_feedback
    attach_feedback(folder, vacancies)
    attach_examples(folder, vacancies, profile_bucket)
    return {"as_of": as_of.isoformat(), "company": companies[company_id], "vacancies": vacancies}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=ROOT / "data")
    parser.add_argument("--output", type=Path, default=ROOT / "public/dashboard.json")
    parser.add_argument("--company-id", default="c01")
    parser.add_argument("--as-of", type=date.fromisoformat, default=AS_OF)
    args = parser.parse_args()
    dashboard = build_dashboard(args.data_dir, args.company_id, args.as_of)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(dashboard, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(f"{args.output}: {len(dashboard['vacancies'])} вакансий")


if __name__ == "__main__":
    main()
