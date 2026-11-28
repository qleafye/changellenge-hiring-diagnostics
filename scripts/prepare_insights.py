"""Extract traceable observable excerpts for one offline model review."""
import argparse
import csv
import hashlib
import json
from pathlib import Path


def rows(data, name):
    with (data / (name + ".csv")).open(encoding="utf-8-sig", newline="") as file:
        yield from csv.DictReader(file)


def fingerprint(packet):
    return hashlib.sha256(json.dumps(packet, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def diagnostic_context(row):
    fields = ("diagnostic_status", "problem_category", "primary_metric", "short_problem",
              "cause_with_evidence", "actual_metrics", "benchmark_metrics", "benchmark_segment",
              "benchmark_sample_size", "benchmark_company_count", "funnel", "responsibility",
              "responsibility_evidence", "employer_action", "platform_action", "additional_data_required",
              "limitations", "evidence", "candidates_needing_attention", "status")
    context = {key: row[key] for key in fields}
    context["feedback_summary"] = {k: v for k, v in row["feedback_summary"].items() if k != "excerpts"}
    return context


def prepare(data, dashboard):
    diagnoses = {row["vacancy_id"]: diagnostic_context(row) for row in dashboard["vacancies"]}
    vacancies = list(rows(data, "vacancies"))
    demo = [v for v in vacancies if v["company_id"] == "c01"]
    reviews = {v["vacancy_id"]: [] for v in demo}
    for index, row in enumerate(rows(data, "candidate_feedback"), start=1):
        if row["vacancy_id"] in reviews:
            reviews[row["vacancy_id"]].append((index, row))
    hired_ids = {r["vacancy_id"] for r in rows(data, "applications") if r["status"] == "hired"}
    peers = [v for v in vacancies if v["company_id"] != "c01" and v["vacancy_id"] in hired_ids]
    result = {}
    if {v["vacancy_id"] for v in demo} != diagnoses.keys():
        raise ValueError("Состав портфеля в CSV и расчёте различается")
    for vacancy in demo:
        vid = vacancy["vacancy_id"]
        candidates = [v for v in peers if v["role"] == vacancy["role"] and v["grade"] == vacancy["grade"]]
        candidates.sort(key=lambda v: (v["city"] != vacancy["city"], v["remote"] != vacancy["remote"], v["vacancy_id"]))
        excerpts = {vid: vacancy["description"]}
        # Distribute the review window over the available chronology.
        ordered = sorted(reviews[vid], key=lambda item: (item[1]["date"], item[0]))
        for i in range(min(len(ordered), 8)):
            index, row = ordered[i * len(ordered) // min(len(ordered), 8)]
            excerpts[f"review-{index}"] = row["text"]
        for peer in candidates[:1]:
            excerpts["peer-" + peer["vacancy_id"]] = peer["description"]
        packet = {"role": vacancy["role"], "grade": vacancy["grade"], "city": vacancy["city"], "diagnosis": diagnoses[vid], "sources": excerpts}
        result[vid] = {**packet, "input_hash": fingerprint(packet)}
    return result


def verify(packets, insights):
    for key, insight in insights.items():
        packet = packets[key]
        if insight["input_hash"] != packet["input_hash"]:
            raise ValueError(f"{key}: устаревший разбор")
        if "diagnosis" in packet:
            diagnosis = packet["diagnosis"]
            if insight.get("responsibility") != diagnosis["responsibility"]:
                raise ValueError(f"{key}: зона ответственности изменилась")
            if insight.get("action") != diagnosis["employer_action"]:
                raise ValueError(f"{key}: действие расходится с возможностями работодателя")
        observations = insight["observations"]
        highlights = set()
        for claim in observations:
            if claim.get("highlight"):
                if claim["source"] != key:
                    raise ValueError(f"{key}: подсветка должна ссылаться на само объявление")
                highlights.add((claim["source"], claim["quote"]))
        refinement = insight.get("employer_action_refinement")
        if refinement is not None:
            diagnosis = packet["diagnosis"]
            eligible = (diagnosis["status"] == "open" and diagnosis["diagnostic_status"] in {"problem", "attention"}
                        and diagnosis["problem_category"] == "profile" and diagnosis["employer_action"]
                        and diagnosis["responsibility"] not in {"platform", "external"})
            if (not eligible or not isinstance(refinement, dict)
                    or not isinstance(refinement.get("text"), str) or not refinement["text"].strip()
                    or (refinement.get("source"), refinement.get("quote")) not in highlights):
                raise ValueError(f"{key}: уточнение требует применимого действия и цитаты из объявления")
        for group in ("observations", "themes"):
            for claim in insight[group]:
                references = [claim, *claim.get("related_sources", [])]
                source_ids = set()
                for reference in references:
                    source = reference["source"]
                    quote = reference["quote"]
                    if not quote.strip() or quote not in packet["sources"].get(source, ""):
                        raise ValueError(f"{key}: цитата отсутствует в указанном источнике")
                    source_ids.add(source)
                if group == "observations" and (key not in source_ids or not any(s.startswith("peer-") for s in source_ids)):
                    raise ValueError(f"{key}: для сравнения нужны цитаты из обеих вакансий")
                if group == "themes" and any(not s.startswith("review-") for s in source_ids):
                    raise ValueError(f"{key}: тема должна ссылаться на отзыв")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-dir", type=Path, default=Path("data"))
    parser.add_argument("--dashboard", type=Path, default=Path("public/dashboard.json"))
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    packets = prepare(args.data_dir, json.loads(args.dashboard.read_text(encoding="utf-8")))
    path = Path("ai/inputs.json")
    if args.verify:
        if packets != json.loads(path.read_text(encoding="utf-8")):
            raise ValueError("Снимок источников изменился")
        verify(packets, json.loads(Path("public/insights.json").read_text(encoding="utf-8")))
    else:
        path.parent.mkdir(exist_ok=True)
        path.write_text(json.dumps(packets, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{len(packets)} input packets")
