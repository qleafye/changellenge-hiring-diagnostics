"""Examples preserve real synthetic source links and are independent of diagnostic labels."""
import csv
import json
from collections import Counter
from pathlib import Path

import pytest

from analytics import profile_bucket
from applicant_examples import STATUS, attach_examples


ROOT = Path(__file__).resolve().parents[1]


def write_rows(folder, table, rows):
    with (folder / (table + ".csv")).open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)


def test_examples_show_contrasting_profiles_and_ignore_diagnosis(tmp_path):
    vacancy = dict(vacancy_id="one", role="Аналитик", grade="middle", salary_to=150000)
    people = []
    for index, (role, grade, years, salary, adjacent) in enumerate([
        ("Аналитик", "middle", 4, 130000, ""), ("Аналитик", "junior", 1, 100000, ""),
        ("смежная", "middle", 4, 120000, "Аналитик"), ("Аналитик", "senior", 8, 140000, ""),
        ("Аналитик", "middle", 3, 190000, ""), ("Другая", "middle", 4, 150000, ""),
    ]):
        people.append(dict(candidate_id=str(index), role=role, grade=grade, experience_years=str(years),
                           expected_salary=str(salary), adjacent_specialization=adjacent,
                           skills="SQL;Excel", resume_summary=f"Синтетический текст {index}."))
    applications = [dict(application_id=f"a{i}", vacancy_id="one", candidate_id=str(i), applied_at=f"2026-07-0{i+1}",
                         status="hired", status_is_known="false") for i in range(6)]
    write_rows(tmp_path, "applications", applications)
    write_rows(tmp_path, "candidates", people)
    write_rows(tmp_path, "vacancies", [{"vacancy_id": "one", "description": "Опыт от 2 лет."}])
    attach_examples(tmp_path, [vacancy], profile_bucket)
    examples = vacancy["applicant_examples"]
    assert len(examples) == 5
    assert {"junior", "middle", "senior"} <= {r["grade"] for r in examples}
    assert any(r["adjacent_specialization"] for r in examples)
    assert any(r["role"] == "Аналитик" and r["grade"] == "middle" for r in examples)
    assert all(r["observed_status"] == "Статус не передан" for r in examples)
    vacancy["problem_category"] = "process"
    vacancy["responsibility"] = "employer"
    attach_examples(tmp_path, [vacancy], profile_bucket)
    assert vacancy["applicant_examples"] == examples


@pytest.mark.skipif(not (ROOT / "data/applications.csv").exists(), reason="full CSVs are generated locally")
def test_every_published_example_matches_primary_sources():
    def rows(table):
        with (ROOT / "data" / (table + ".csv")).open(encoding="utf-8-sig", newline="") as stream:
            yield from csv.DictReader(stream)
    vacancies = json.loads((ROOT / "public/dashboard.json").read_text(encoding="utf-8"))["vacancies"]
    wanted = {e["application_ref"] for v in vacancies for e in v["applicant_examples"]}
    apps = {}
    counts = Counter()
    for app in rows("applications"):
        counts[app["vacancy_id"]] += 1
        if app["application_id"] in wanted:
            apps[app["application_id"]] = app
    ids = {a["candidate_id"] for a in apps.values()}
    candidates = {c["candidate_id"]: c for c in rows("candidates") if c["candidate_id"] in ids}
    for v in vacancies:
        examples = v["applicant_examples"]
        assert len(examples) == min(counts[v["vacancy_id"]], 5)
        assert len({e["application_ref"] for e in examples}) == len(examples)
        for e in examples:
            app = apps[e["application_ref"]]
            person = candidates[app["candidate_id"]]
            assert app["vacancy_id"] == v["vacancy_id"]
            assert e["role"] == person["role"] and e["grade"] == person["grade"]
            assert e["experience_years"] == int(person["experience_years"])
            assert e["expected_salary"] == int(person["expected_salary"])
            assert e["skills"] == person["skills"].split(";")
            assert e["resume_summary"] == person["resume_summary"]
            assert e["applied_at"] == app["applied_at"]
            assert e["observed_status"] == (STATUS[app["status"]] if app["status_is_known"] == "true" else "Статус не передан")
