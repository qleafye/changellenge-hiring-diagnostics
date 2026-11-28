"""Summarise voluntary feedback after objective vacancy diagnosis."""
import csv
from collections import defaultdict
from pathlib import Path


def attach_feedback(folder: Path, vacancies):
    applicants = {row["vacancy_id"]: set() for row in vacancies}
    with (folder / "applications.csv").open(newline="", encoding="utf-8-sig") as source:
        for application in csv.DictReader(source):
            vid = application["vacancy_id"]
            if vid in applicants:
                applicants[vid].add(application["candidate_id"])

    reviews = defaultdict(list)
    path = folder / "candidate_feedback.csv"
    available = path.exists()
    if available:
        with path.open(newline="", encoding="utf-8-sig") as source:
            for index, review in enumerate(csv.DictReader(source), 1):
                vid = review["vacancy_id"]
                if vid in applicants:
                    reviews[vid].append((index, review))

    for vacancy in vacancies:
        vid = vacancy["vacancy_id"]
        items = sorted(reviews[vid], key=lambda item: (item[1]["date"], item[0]))
        people = applicants[vid]
        authors = {r.get("candidate_id") for _, r in items}
        linked = available and authors <= people
        n = min(3, len(items))
        excerpts = []
        for pos in range(n):
            idx, review = items[pos * len(items) // n]
            excerpts.append({"source": f"review-{idx}", "text": review["text"], "date": review["date"]})
        vacancy["feedback_summary"] = {
            "review_count": len(items) if available else None, "applicant_count": len(people),
            "respondent_count": len(authors) if linked else None,
            "respondent_share": len(authors) / len(people) if linked and people else None,
            "excerpts": excerpts,
        }
