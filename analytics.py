"""Point-in-time diagnostics from employer-visible records. Standard library only."""
from __future__ import annotations

import argparse
import csv
import json
import math
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from pathlib import Path
from statistics import median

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
    profile: dict
    quality: dict


# Minimum observed denominators are symmetric for the target and every market peer.
MINIMUM = {"views_per_day": 7, "view_to_apply": 80, "share_relevant": 12,
           "apply_to_invite": 12, "relevant_invite_rate": 12,
           "screening_quality_gap": 12,
           "median_hours_to_first_action": 8, "share_unprocessed_7d": 10,
           "offer_accept": 4, "salary_midpoint": 1, "remote_share": 1,
           "share_status_known": 8, "share_salary_above_range": 10}
TRANSITIONS = {
    "invite_to_interview": ("invited", "interviewed", 21),
    "interview_to_offer": ("interviewed", "offered", 7),
    "offer_to_hire": ("offered", "hired", 7),
}
for transition in TRANSITIONS:
    MINIMUM[transition] = 8
    MINIMUM[transition + "_days"] = 5


def observe(row, as_of, exposure, applications, candidates, events):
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
    screening_groups = defaultdict(Counter)
    response_hours = []
    mature = timely = invited_week = relevant_decisions = relevant_invites = 0
    known = post_known = post_invited = matched_applies = 0
    outcomes = Counter()
    mature_stage = Counter()
    converted_stage = Counter()
    duration_days = defaultdict(list)
    for app in applications:
        at = datetime.fromisoformat(app["applied_at"])
        if not start <= at.date() <= end:
            continue
        counts["applied"] += 1
        matched_applies += at.date() in days
        history = {kind: stamp for kind, stamp in events.get(app["application_id"], {}).items()
                   if at <= stamp <= end_time}
        is_known = app["status_is_known"].lower() in {"true", "1"}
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
        if person and row.get("salary_to") and person.get("expected_salary"):
            observed_salaries.append(float(person["expected_salary"]) > float(row["salary_to"]))
        first = app.get("first_hr_action_at")
        if first:
            first_at = datetime.fromisoformat(first)
            if at <= first_at <= end_time:
                response_hours.append((first_at - at).total_seconds() / 3600)
        decision = history.get("invited") or history.get("rejected_screening")
        if end_time - at >= WEEK:
            mature += 1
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
    for metric in TRANSITIONS:
        actual[metric] = ratio(converted_stage[metric], mature_stage[metric])
        bases[metric] = mature_stage[metric]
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
               "mature_applications": mature}
    quality["screening_subgroups"] = {name: {"decisions": group["decisions"], "invites": group["invites"]}
                                      for name, group in (("high", high), ("other", other))}
    return Observation(row, age, coverage, funnel, actual, bases, profile, quality)


def load_observations(folder: Path, as_of: date):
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
        result.append(observe(row, as_of, exposure[key], applicants[key], candidates, events))
    return result


def eligible(obs, metric):
    if obs.values[metric] is None or obs.bases[metric] < MINIMUM[metric]:
        return False
    if metric in {"views_per_day", "view_to_apply"}:
        return obs.age >= 7 and obs.coverage >= 0.75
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
        if metric == "views_per_day":
            return [exact + ("remote",), ("role", "city", "remote"), exact, ("role", "city")]
        if metric == "remote_share":
            return [("role", "city"), ("role",)]
        return [exact + ("remote",), exact, ("role", "grade"), ("role",)]

    def benchmark(self, obs, metric):
        company = obs.row["company_id"]
        fallback = None
        for fields in self.segments(metric):
            values = tuple(obs.row[k] for k in fields)
            ages = (None,) if metric in {"salary_midpoint", "remote_share"} else (self.age_band(obs.age), None)
            for age in ages:
                group_key = ((metric, fields, values), age)
                key = (company, group_key)
                if key not in self.cache:
                    peers = [(co, value) for co, value in self.groups[group_key] if co != company]
                    companies = len({co for co, value in peers})
                    required = 4 if metric == "salary_midpoint" else 8
                    value = None
                    if len(peers) >= required and companies >= 3:
                        sample = [v for co, v in peers]
                        value = sum(sample) / len(sample) if metric == "remote_share" else median(sample)
                    segment = " · ".join(values + (age or "все сроки публикации",))
                    self.cache[key] = value, len(peers), companies, segment
                result = self.cache[key]
                if result[0] is not None:
                    if result[1] >= 30 and result[2] >= 10:
                        return result
                    if fallback is None:
                        fallback = result
        return fallback or result


@dataclass(frozen=True)
class Rule:
    category: str
    stage: str
    label: str
    recommendation: str
    hypothesis: str
    success: str
    unit: str


RULES = {
    "views_per_day": Rule("visibility", "Охват вакансии", "Просмотров за день публикации",
        "Проверьте рубрику и город публикации, затем протестируйте один дополнительный канал на неделю.",
        "Аудитория может редко встречать вакансию в выбранных каналах.", "Просмотры за активный день", "дополнительных просмотров"),
    "view_to_apply": Rule("attraction", "Просмотры → отклики", "Доля просмотров с откликом",
        "Покажите условия и первые задачи в начале карточки. Сравните конверсию за следующие 100 просмотров.",
        "Условия или описание роли могут расходиться с ожиданиями читателей.", "Конверсия просмотра в отклик", "дополнительных откликов"),
    "share_relevant": Rule("profile", "Отклики → подходящие резюме", "Резюме с нужной ролью, грейдом и опытом",
        "Уточните в заголовке грейд и опишите обязательный опыт. Проверьте состав следующих 20 резюме.",
        "Формулировки о задачах и опыте могут привлекать кандидатов другого уровня.", "Доля релевантных резюме", "дополнительных подходящих резюме"),
    "median_hours_to_first_action": Rule("process", "Отклики → первый разбор", "Медиана времени до первого действия, ч",
        "Назначьте ответственного за новые отклики и поставьте проверку очереди дважды в день.",
        "Очередь может ждать первого разбора дольше, чем у похожих работодателей.", "Медиана часов до первого действия", "часов до первого действия"),
    "share_unprocessed_7d": Rule("process", "Отклики → решение за 7 дней", "Без решения за первые 7 дней",
        "Разберите очередь старше недели и назначьте владельца каждому отклику. Проверьте следующую недельную когорту.",
        "Отклики могут оставаться без решения о скрининге, даже когда резюме уже открывали.", "Доля откликов без решения за 7 дней", "дополнительных решений за неделю"),
    "relevant_invite_rate": Rule("process", "Скрининг → приглашение", "Приглашены среди рассмотренных релевантных кандидатов",
        "Сверьте с руководителем критерии отбора на десяти отказах подходящим по роли и грейду кандидатам.",
        "Дополнительный фильтр на скрининге может исключать подходящие резюме.", "Доля приглашений среди рассмотренных релевантных резюме", "дополнительных приглашений"),
    "screening_quality_gap": Rule("process", "Скрининг → приглашение", "Разница долей приглашений по оценке оформления резюме",
        "Пересмотрите с руководителем десять отказов релевантным кандидатам и проверьте, какие рабочие критерии обосновывают решение.",
        "Отбор может быть чувствителен к оформлению резюме даже при совпадении роли, грейда и опыта.", "Разрыв долей приглашений между группами резюме", "дополнительных приглашений"),
    "offer_accept": Rule("process", "Офферы → наймы", "Принятые офферы среди известных решений",
        "Соберите причины отказов по завершённым офферам и проверьте условия до следующего предложения.",
        "Финальные условия или сроки принятия решения могут снижать принятие офферов.", "Доля принятых офферов среди решённых", "дополнительных принятых офферов"),
    "invite_to_interview": Rule("process", "Приглашения → интервью", "Интервью за 21 день после приглашения",
        "Проверьте переписку по несостоявшимся встречам и предложите кандидату несколько слотов сразу после приглашения.",
        "Кандидаты могут теряться во время согласования интервью.", "Доля приглашений с интервью за 21 день", "дополнительных интервью"),
    "interview_to_offer": Rule("process", "Интервью → офферы", "Офферы за 7 дней после интервью",
        "Разберите решения по завершённым интервью с руководителем и согласуйте срок финального ответа.",
        "Критерии интервью или согласование предложения могут задерживать переход к офферу.", "Доля интервью с оффером за 7 дней", "дополнительных офферов"),
}

HEADLINES = {
    "views_per_day": "Вакансию просматривают реже, чем похожие объявления",
    "view_to_apply": "После просмотра вакансии кандидаты редко откликаются",
    "share_relevant": "Среди откликов мало резюме с нужной ролью и уровнем опыта",
    "median_hours_to_first_action": "Отклики долго ждут первого разбора",
    "share_unprocessed_7d": "Отклики остаются без решения дольше недели",
    "relevant_invite_rate": "Подходящие по профилю кандидаты редко получают приглашение",
    "screening_quality_gap": "Кандидатов одного профиля приглашают с разной частотой",
    "offer_accept": "Кандидаты редко принимают предложения о работе",
    "invite_to_interview": "После приглашения кандидаты редко доходят до интервью",
    "interview_to_offer": "После интервью мало кандидатов получают оффер",
}

SHORT_ACTIONS = {
    "views_per_day": "Проверьте рубрику объявления и протестируйте дополнительный канал.",
    "view_to_apply": "Покажите описание пяти специалистам этого профиля и спросите, что мешает откликнуться.",
    "share_relevant": "Уточните грейд и обязательный опыт в заголовке и первых строках.",
    "median_hours_to_first_action": "Назначьте ответственного за ежедневный разбор новых откликов.",
    "share_unprocessed_7d": "Разберите просроченные отклики и закрепите за каждым ответственного.",
    "relevant_invite_rate": "Сверьте с руководителем десять отказов по подходящим резюме.",
    "screening_quality_gap": "Проверьте десять отказов по резюме с оценкой оформления до 3.",
    "offer_accept": "Разберите причины отказов и заранее согласуйте условия следующего оффера.",
    "invite_to_interview": "Предлагайте два слота встречи сразу после приглашения.",
    "interview_to_offer": "Согласуйте с руководителем срок решения после интервью.",
}

CAUSE_TEMPLATES = {
    "views_per_day": "Канал публикации может давать мало трафика — {value} просмотра за день при ориентире {peer}.",
    "view_to_apply": "Причина пока неизвестна: отклик оставляют {value} читателей при ориентире {peer}.",
    "share_relevant": "Описание может привлекать людей другого уровня — требованиям соответствуют {value} резюме при ориентире {peer}.",
    "median_hours_to_first_action": "Возможно, очередь разбирают редко — до первого действия проходит {value} ч при ориентире {peer} ч.",
    "share_unprocessed_7d": "Возможно, очередь растёт — без решения за неделю остаются {value} откликов при ориентире {peer}.",
    "relevant_invite_rate": "Возможно, скрининг слишком строгий — приглашают {value} подходящих кандидатов при ориентире {peer}.",
    "screening_quality_gap": "На отбор может влиять оформление — разрыв между группами {value} при ориентире {peer}.",
    "offer_accept": "Условия оффера могут расходиться с ожиданиями — его принимают {value} кандидатов при ориентире {peer}.",
    "invite_to_interview": "Возможно, сложно согласовать встречу — до интервью доходят {value} приглашённых при ориентире {peer}.",
    "interview_to_offer": "Согласование может затягиваться — оффер за неделю получают {value} участников интервью при ориентире {peer}.",
}


def fmt(metric, value):
    if metric == "screening_quality_gap":
        return f"{value * 100:.0f} п. п."
    if metric in {"views_per_day", "median_hours_to_first_action"}:
        return f"{value:.1f}".replace(".", ",")
    return f"{value * 100:.0f} %"


def attraction_context(obs, bench):
    row, value = obs.row, obs.values
    result = []
    market_salary = bench["salary_midpoint"]
    if market_salary and value["salary_midpoint"] and value["salary_midpoint"] < 0.86 * market_salary:
        gap = (1 - value["salary_midpoint"] / market_salary) * 100
        result.append(("salary", f"Середина вилки ниже медианы сегмента на {gap:.0f} %. Это может сдерживать отклики.",
                       "Обсудите с нанимающим руководителем вилку и укажите согласованную сумму в первых строках вакансии."))
    if row.get("remote") == "office" and (bench["remote_share"] or 0) >= 0.45:
        result.append(("office", f"Вакансия офисная. У {bench['remote_share']:.0%} сопоставимых вакансий возможна полностью удалённая работа.",
                       "Проверьте возможность гибридного формата и явно укажите число офисных дней."))
    if row.get("mentions_stack") == "false" and row.get("mentions_remote") == "false":
        result.append(("description", "В тексте не указаны инструменты и формат работы. Читателю может не хватать конкретики.",
                       "Добавьте задачи на первый месяц, рабочие инструменты и формат работы. Сравните следующие 100 просмотров."))
    description = row.get("description", "").lower()
    if row.get("grade") == "junior" and "от 3 лет" in description:
        result.append(("experience", "Для junior указан опыт от трёх лет. Это требование может отсекать начинающих.",
                       "Согласуйте минимальный опыт с руководителем и замените требование стажа примерами задач."))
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
    if metric == "views_per_day":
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


def diagnose(obs, market, as_of):
    row, actual = obs.row, obs.values
    bench, details = {}, {}
    for metric in MINIMUM:
        peer, count, companies, segment = market.benchmark(obs, metric)
        bench[metric] = rounded(peer)
        details[metric] = {"denominator": obs.bases[metric], "benchmark_sample_size": count,
                           "benchmark_company_count": companies, "benchmark_segment": segment,
                           "benchmark_reliability": "insufficient" if peer is None else "standard"
                           if count >= 30 and companies >= 10 else "limited",
                           "eligible": eligible(obs, metric) and peer is not None}
    context = attraction_context(obs, bench)
    signals = []
    limits = []
    for metric, rule in RULES.items():
        if not details[metric]["eligible"] or obs.age < 7:
            continue
        value, peer = actual[metric], bench[metric]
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
        elif metric not in {"views_per_day", "median_hours_to_first_action"}:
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
    signals.sort(key=lambda signal: -signal["strength"])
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
        limits.append("Для вывода о составе аудитории нужны 12 резюме с указанными ролью, грейдом и опытом.")
    if not enough:
        limits.append("Ни для одного этапа пока нет одновременно достаточной базы вакансии и сопоставимого рынка.")
    status = "normal" if obs.age >= 7 and len(assessed) >= 3 else "insufficient"
    metric = signals[0]["metric"] if signals else next((k for k in RULES if k in enough), "views_per_day")
    meta = details[metric]
    confidence = "low"
    evidence, hypotheses = [], []
    impact, unit, cat, stage, success = None, "", None, None, ""
    severity, priority = "low", 0
    if signals:
        top = signals[0]
        rule = RULES[metric]
        cat, stage, success = rule.category, rule.stage, rule.success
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
        hypotheses, rec = [rule.hypothesis], rule.recommendation
        if metric == "view_to_apply" and context:
            hypotheses, rec = [item[1] for item in context], context[0][2]
        diff = abs(actual[metric] - bench[metric])
        impact = diff if metric == "median_hours_to_first_action" else diff * obs.bases[metric]
        impact, unit = round(impact, 1), rule.unit
        limits.append("Сценарий рассчитан при достижении медианы на том же объёме наблюдений. Причинный эффект не измерен.")
        headline = HEADLINES[metric]
        value = fmt(metric, actual[metric])
        peer = fmt(metric, bench[metric])
        if metric == "median_hours_to_first_action":
            value, peer = f"{actual[metric]:.0f}", f"{bench[metric]:.0f}"
        cause = CAUSE_TEMPLATES[metric].format(value=value, peer=peer)
        action = SHORT_ACTIONS[metric]
        if metric == "share_relevant":
            other = obs.profile.get("share_other_role") or 0
            grade_mismatch = sum(obs.profile.get(key) or 0 for key in ("share_underqualified", "share_overqualified"))
            if other > grade_mismatch:
                cause = f"Роль может быть неясна из заголовка: {other:.0%} резюме относятся к другой профессии."
                action = "Укажите основную специализацию в заголовке и первую задачу в описании."
                hypotheses, rec = [cause], action
        if metric == "screening_quality_gap":
            hi = obs.quality["screening_subgroups"]["high"]
            lo = obs.quality["screening_subgroups"]["other"]
            cause = (f"Оформление может влиять на отбор: при оценке 4–5 приглашают {hi['invites']/hi['decisions']:.0%} случаев, "
                     f"при 1–3 — {lo['invites']/lo['decisions']:.0%}.")
            confidence = "low"
            limits.append("Группы рассмотренных релевантных кандидатов могут различаться по навыкам. "
                          "Сценарий сохраняет долю приглашений группы 4–5 и сокращает разрыв до рыночного.")
        if metric == "view_to_apply" and context:
            kind = context[0][0]
            if kind == "salary":
                gap = 1 - actual["salary_midpoint"] / bench["salary_midpoint"]
                cause = f"Середина вилки ниже медианы на {gap:.0%}, поэтому зарплата может сдерживать отклики."
                action = "Согласуйте рыночную вилку и опубликуйте её в карточке."
            elif kind == "office":
                cause = f"Офисный формат может сужать аудиторию — у {bench['remote_share']:.0%} похожих вакансий доступна удалённая работа."
                action = "Проверьте возможность гибрида и укажите число офисных дней."
            elif kind == "description":
                action = "Укажите рабочие инструменты и формат работы в описании."
                cause = f"Тексту может не хватать конкретики — в нём не описаны ни инструменты, ни формат работы, а откликаются {fmt(metric, actual[metric])} читателей."
            else:
                cause = f"Требование трёх лет опыта для junior может сдерживать отклики — их оставляют {fmt(metric, actual[metric])} читателей."
                action = "Согласуйте минимальный опыт и опишите требования через задачи."
        if metric == "median_hours_to_first_action":
            unit = "часов сокращения медианы"
        priority = round(min(100, 18 * min(score, 3) + 17 * min(1, obs.bases[metric] / (3 * MINIMUM[metric]))
                             + {"high": 16, "medium": 11, "low": 5}[confidence]
                             + (12 if row["status"] == "open" else 0)))
    elif status == "normal":
        headline = "Измеренные этапы воронки близки к рынку"
        confidence = "medium" if any(details[k]["benchmark_reliability"] == "standard" for k in enough) else "low"
        evidence = [f"{RULES[k].label} — {fmt(k, actual[k])}, рынок — {fmt(k, bench[k])}."
                    for k in RULES if k in enough][:3]
        rec = "Сохраните текущие условия и повторите сравнение после следующей недели наблюдений."
        cause = evidence[0] if evidence else f"Для сравнения доступны {len(enough)} показателей."
        action = "Сравните показатели после следующей недели наблюдений."
    else:
        headline = "Данных для устойчивого вывода пока мало"
        rec = "Проверьте учёт просмотров и статусов откликов. Повторите сравнение после накопления наблюдений."
        evidence = [f"Активных дней — {obs.age}, откликов — {obs.funnel['applies']}, зрелых откликов — {obs.quality['mature_applications']}."]
        cause = (f"Причина пока неясна — откликов за {obs.age} дн. всего {obs.funnel['applies']}, "
                 f"дней с измеренными просмотрами — {obs.quality['days_observed']}.")
        action = ("Проверьте передачу просмотров из площадки." if obs.coverage < 0.75
                  else "Дождитесь полной недели наблюдений." if obs.age < 7
                  else "Проверьте учёт событий и накопите зрелую когорту откликов.")
    if metric == "view_to_apply" and signals and not context:
        hypotheses, rec = [], action
    if row["status"] != "open" and status == "insufficient":
        rec = action = "Перед следующей публикацией проверьте передачу просмотров и статусов."
    if metric == "median_hours_to_first_action" and signals:
        limits.append(f"Первое действие известно для {obs.bases[metric]} из {obs.funnel['applies']} откликов. Для остальных время ожидания ещё неизвестно.")
    if row["status"] == "withdrawn":
        limits.append("Вакансию сняли. Причина снятия и вероятность найма по этой воронке неизвестны.")
    if row["status"] != "open" and signals:
        rec = "Для следующего открытия вакансии. " + rec
        action = "При следующем открытии " + action[0].lower() + action[1:]
    if row["status"] != "open" and status == "normal":
        action = "Используйте эту воронку для сравнения при следующем открытии."
    return {**{k: row[k] for k in ("vacancy_id", "role", "grade", "city", "remote", "status", "published_at")},
            "closed_at": row.get("closed_at") or None, "salary_from": number(row.get("salary_from")),
            "positions": int(row["positions"]) if row.get("positions") else None,
            "salary_to": number(row.get("salary_to")), "age_days": obs.age, "diagnostic_status": status,
            "problem_category": cat, "affected_stage": stage, "severity": severity, "priority_score": priority,
            "evidence": evidence, "actual_metrics": {k: rounded(v) for k, v in actual.items()},
            "benchmark_metrics": bench, "metric_details": details, "benchmark_sample_size": meta["benchmark_sample_size"],
            "benchmark_company_count": meta["benchmark_company_count"], "benchmark_segment": meta["benchmark_segment"],
            "primary_metric": metric if signals else None, "hypotheses": hypotheses, "recommendation": rec,
            "potential_impact": impact, "impact_unit": unit, "confidence_level": confidence,
            "data_coverage": rounded(obs.coverage), "limitations": limits, "success_metric": success,
            "ai_insights": None, "calculated_at": as_of.isoformat(), "headline": headline,
            "short_problem": headline.rstrip(".") + ".", "cause_with_evidence": cause, "next_action": action,
            "funnel": obs.funnel, "profile": {k: rounded(v) for k, v in obs.profile.items()},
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
