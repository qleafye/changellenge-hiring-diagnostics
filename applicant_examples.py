"""Select a small, diverse set of actual applications without using diagnostic outcomes."""
import csv
import random
import re
from collections import defaultdict
from pathlib import Path


STATUS = {
    "new": "Получен отклик", "viewed": "Резюме просмотрено",
    "invited": "Отправлено приглашение", "interview": "Собеседование",
    "rejected_screening": "Отказ после разбора резюме",
    "rejected_interview": "Отказ после собеседования",
    "offer": "Сделано предложение", "offer_declined": "Кандидат отклонил предложение",
    "hired": "Найм зарегистрирован", "withdrawn": "Отклик отозван",
}


def read_rows(folder: Path, table: str):
    with (folder / (table + ".csv")).open(encoding="utf-8-sig", newline="") as stream:
        yield from csv.DictReader(stream)


def amount(value):
    return int(float(value)) if value not in (None, "") else None


def minimum_experience_years(description):
    experience = r"(?:опыт\w*|стаж\w*)"
    threshold = r"(?:от|не менее|не меньше|минимум)\s+(\d+)(?:-х)?\s+(?:лет|год\w*)\b"
    for pattern in (experience + r"[^.!?;\d]{0,45}?" + threshold,
                    threshold + r"\s+(?:коммерческ\w*\s+|профессиональн\w*\s+)?" + experience):
        match = re.search(pattern, description, re.I)
        if match:
            return int(match[1])
    return None


def profile_labels(vacancy, candidate, bucket):
    labels = {bucket} if bucket else set()
    if candidate.get("adjacent_specialization") == vacancy["role"] and candidate["role"] != vacancy["role"]:
        labels.add("adjacent")
    expected = amount(candidate.get("expected_salary"))
    maximum = amount(vacancy.get("salary_to"))
    if expected is not None and maximum is not None and expected > maximum:
        labels.add("salary")
    return labels


def describe(vacancy, candidate, application, description):
    expected = amount(candidate.get("expected_salary"))
    maximum = amount(vacancy.get("salary_to"))
    adjacent = candidate.get("adjacent_specialization") or None
    if candidate["role"] == vacancy["role"]:
        differences = [f"Профессия совпадает: {vacancy['role']}."]
    elif adjacent == vacancy["role"]:
        differences = [f"Основной профиль в анкете смежный; среди специализаций указана роль вакансии «{adjacent}»."]
    else:
        differences = [f"В вакансии указана роль «{vacancy['role']}», в анкете — «{candidate['role']}»."]
    if candidate["grade"] == vacancy["grade"]:
        differences.append(f"Заявленный уровень совпадает: {vacancy['grade']}.")
    else:
        differences.append(f"Уровень вакансии — {vacancy['grade']}, в резюме указан {candidate['grade']}.")
    years = amount(candidate.get("experience_years"))
    minimum = minimum_experience_years(description)
    if minimum is not None and years is not None:
        differences.append(f"Минимальный стаж по объявлению — {minimum} г. Общий стаж в резюме — {years} г. "
                           "Коммерческий стаж отдельно не указан.")
    if expected is not None and maximum is not None and expected > maximum:
        differences.append(f"Ожидания превышают верхнюю границу вилки на {expected - maximum:,} ₽ в месяц.".replace(",", " "))
    known = str(application["status_is_known"]).lower() in {"1", "true"}
    return {
        "application_ref": application["application_id"], "applied_at": application["applied_at"],
        "role": candidate["role"], "grade": candidate["grade"], "experience_years": years,
        "adjacent_specialization": adjacent, "skills": [s for s in candidate["skills"].split(";") if s],
        "expected_salary": expected, "resume_summary": candidate["resume_summary"],
        "observed_status": STATUS.get(application["status"], "Статус не передан") if known else "Статус не передан",
        "differences": differences,
    }


def attach_examples(folder, vacancies, classify):
    by_vacancy = {v["vacancy_id"]: v for v in vacancies}
    applications = defaultdict(list)
    used_candidates = set()
    for row in read_rows(folder, "applications"):
        if row["vacancy_id"] in by_vacancy:
            applications[row["vacancy_id"]].append(row)
            used_candidates.add(row["candidate_id"])
    profiles = {r["candidate_id"]: r for r in read_rows(folder, "candidates") if r["candidate_id"] in used_candidates}
    descriptions = {r["vacancy_id"]: r["description"] for r in read_rows(folder, "vacancies") if r["vacancy_id"] in by_vacancy}
    for vid, vacancy in by_vacancy.items():
        # A fixed shuffle breaks CSV ordering. Neither status nor diagnosis participates in sampling.
        records = applications[vid]
        random.Random("application-examples-v1-" + vid).shuffle(records)
        options = []
        for app in records:
            candidate = profiles.get(app["candidate_id"])
            if candidate:
                labels = profile_labels(vacancy, candidate, classify(candidate, vacancy))
                options.append((app, candidate, labels))
        selected = []
        covered = set()
        for label in ("relevant", "under", "adjacent", "over", "salary", "other"):
            if label in covered:
                continue
            for i, item in enumerate(options):
                if label in item[2]:
                    selected.append(options.pop(i))
                    covered.update(item[2])
                    break
            if len(selected) == 5:
                break
        selected.extend(options[:5-len(selected)])
        # Chronology, not professional fit, determines presentation order.
        selected.sort(key=lambda item: (item[0]["applied_at"], item[0]["application_id"]))
        vacancy["applicant_examples"] = [
            describe(vacancy, person, app, descriptions[vid]) for app, person, labels in selected
        ]
