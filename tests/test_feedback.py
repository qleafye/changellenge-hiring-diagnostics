import csv

from feedback import attach_feedback


def write(path, name, header, rows):
    with (path / (name + ".csv")).open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(header)
        writer.writerows(rows)


def test_feedback_only_enriches_and_counts_distinct_applicants(tmp_path):
    vacancies = [{"vacancy_id": vid, "severity": "low", "priority_score": 9} for vid in ("one", "empty")]
    write(tmp_path, "applications", ["vacancy_id", "candidate_id"], [["one", "p"], ["one", "p"], ["one", "q"]])
    attach_feedback(tmp_path, vacancies)
    assert vacancies[0]["feedback_summary"]["review_count"] is None
    header = ["vacancy_id", "date", "rating", "text", "candidate_id"]
    write(tmp_path, "candidate_feedback", header, [["one", "2026-09-01", 1, "Ждал ответ.", "p"]])
    attach_feedback(tmp_path, vacancies)
    assert vacancies[0]["feedback_summary"]["respondent_share"] == 0.5
    assert vacancies[0]["feedback_summary"]["applicant_count"] == 2
    assert vacancies[0]["severity"] == "low" and vacancies[0]["priority_score"] == 9
    assert vacancies[1]["feedback_summary"]["review_count"] == 0
    assert vacancies[1]["feedback_summary"]["respondent_share"] is None
    # An old export contains anonymous reviews. Counts still exist; authorship is unknown.
    write(tmp_path, "candidate_feedback", header[:-1], [["one", "2026-09-01", 5, "Всё понятно."]])
    attach_feedback(tmp_path, vacancies)
    assert vacancies[0]["feedback_summary"]["review_count"] == 1
    assert vacancies[0]["feedback_summary"]["respondent_share"] is None
    assert vacancies[0]["severity"] == "low" and vacancies[0]["priority_score"] == 9
