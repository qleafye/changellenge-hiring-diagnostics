"""Profile the local synthetic market and saved AI packets; makes no LLM calls."""
import argparse
import csv
import hashlib
import json
from collections import Counter, defaultdict
from datetime import date, timedelta
from math import ceil
from pathlib import Path
from statistics import mean, median

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "research/ai_economics"


def compact(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write_csv(path, records):
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(records[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(records)


def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        yield from csv.DictReader(stream)


def source_digest(paths):
    digest = hashlib.sha256()
    for path in paths:
        digest.update(path.read_bytes().replace(b"\r\n", b"\n"))
        digest.update(b"\0")
    return digest.hexdigest()


def rank(values, fraction):
    ordered = sorted(values)
    return ordered[max(0, ceil(fraction * len(ordered)) - 1)]


def measure(qwen_path):
    import tiktoken
    from tokenizers import Tokenizer

    enc = tiktoken.get_encoding("o200k_base")
    harmony = tiktoken.get_encoding("o200k_harmony")
    qwen = Tokenizer.from_file(str(qwen_path))
    tokenizers = {
        "o200k_base": lambda s: len(enc.encode_ordinary(s)),
        "o200k_harmony": lambda s: len(harmony.encode_ordinary(s)),
        "Qwen3.6-27B-FP8": lambda s: len(qwen.encode(s, add_special_tokens=False).ids),
    }
    paths = [ROOT / "ai/prompt.md", ROOT / "ai/inputs.json", ROOT / "public/insights.json", OUT / "output_schema.json"]
    system = paths[0].read_text(encoding="utf-8")
    packets, insights, schema = [read_json(p) for p in paths[1:]]
    if packets.keys() != insights.keys():
        raise ValueError("Input and visible output sets must match.")
    if any(insights[k].get("input_hash") != v["input_hash"] for k,v in packets.items()):
        raise ValueError("Visible outputs must be reviewed against the current input snapshot.")
    per_request, stats = [], []
    for name, count in tokenizers.items():
        records = []
        for vid, packet in packets.items():
            data = compact({"vacancy_id": vid, **packet})
            output = compact(insights[vid])
            parts = dict(system=count(system), packet=count(data), schema=count(compact(schema)), visible=count(output))
            parts["input_content"] = parts["system"] + parts["packet"]
            parts["production_input"] = parts["input_content"] + parts["schema"] + 32
            records.append(parts)
            per_request.append({"tokenizer": name, "vacancy_id": vid, **parts})
        for part in records[0]:
            values = [record[part] for record in records]
            stats.append(dict(tokenizer=name, part=part, n=len(values), min=min(values), max=max(values),
                              mean=round(mean(values), 3), median=median(values), p90=rank(values,.90),
                              p95=rank(values,.95), p99=rank(values,.99), total=sum(values)))
    write_csv(OUT / "token_counts.csv", per_request)
    write_csv(OUT / "token_statistics.csv", stats)
    (OUT / "corpus_hash.json").write_text(json.dumps({
        "sources_lf_sha256": source_digest(paths), "qwen_tokenizer_sha256": hashlib.sha256(qwen_path.read_bytes()).hexdigest(),
        "tiktoken_version": tiktoken.__version__, "framing_assumption_tokens": 32, "pairs":len(packets),
    }, indent=2)+"\n", encoding="utf-8")


def profile_market(data):
    vacancies = list(read_csv(data / "vacancies.csv"))
    statuses = Counter(v["status"] for v in vacancies)
    as_of = date.fromisoformat(read_json(ROOT / "public/dashboard.json")["as_of"])
    day_status = {v["vacancy_id"]:(date.fromisoformat(v["published_at"]),
                  date.fromisoformat(v["closed_at"]) if v["closed_at"] else as_of + timedelta(days=1)) for v in vacancies}
    reviews = defaultdict(list)
    total_reviews = 0
    for r in read_csv(data / "candidate_feedback.csv"):
        total_reviews += 1
        reviews[r["vacancy_id"],date.fromisoformat(r["date"])].append((r["stage"], int(r["rating"])))
    exposures = defaultdict(dict)
    for row in read_csv(data / "funnel_daily.csv"):
        exposures[row["vacancy_id"]][date.fromisoformat(row["date"])] = row
    queue = defaultdict(Counter)
    for vid,(published,closed) in day_status.items():
        cohorts = []
        last_state = None
        review_buffer = 0
        day = published
        while day < min(closed, as_of + timedelta(days=1)):
            s = queue[day]
            s["active"] += 1
            publish = day == published
            reviews_today = reviews.get((vid,day), [])
            review_buffer += len(reviews_today)
            review_trigger = review_buffer >= 3
            if review_trigger:
                review_buffer %= 3
            row = exposures[vid].get(day)
            if row and row["views"]:
                cohorts.append((day, int(row["views"]), int(row["applies"])))
            cohorts = [r for r in cohorts if (day-r[0]).days < 14]
            n, a = sum(r[1] for r in cohorts), sum(r[2] for r in cohorts)
            # Hysteresis avoids jobs for small changes around one threshold.
            new_state = last_state
            if n >= 200 and len(cohorts) >= 7:
                if a/n <= .01:
                    new_state = "low"
                elif a/n >= .02:
                    new_state = "ordinary"
            changed = new_state != last_state and (last_state is not None or new_state == "low")
            if new_state is not None:
                last_state = new_state
            s["published"] += publish
            s["three_new_reviews"] += review_trigger
            s["conversion_band_changed"] += changed
            s["low_band"] += last_state == "low"
            s["unique_jobs"] += publish or review_trigger or changed
            day += timedelta(days=1)
    sampled = []
    for day, s in sorted(queue.items()):
        sampled.append({"date":day.isoformat(), **{key:s[key] for key in ("active","published","three_new_reviews","conversion_band_changed","low_band","unique_jobs")}})
    write_csv(OUT / "historical_queue.csv", sampled)
    counts = {name:sum(1 for _ in read_csv(data/(name+".csv"))) for name in ("companies","applications","application_events")}
    resume_count = candidate_count = 0
    for r in read_csv(data/"candidates.csv"):
        candidate_count += 1
        resume_count += bool(r["resume_summary"].strip())
    report = {**counts,"candidates":candidate_count,"nonempty_resumes":resume_count,"feedback":total_reviews,"vacancies":len(vacancies),
              "open":statuses["open"],"closed_hired":statuses["closed"],"withdrawn":statuses["withdrawn"],
              "as_of":as_of.isoformat(),"queue_days":len(queue),"queue_totals": dict(sum((x for x in queue.values()), Counter())),
              "daily_jobs_p95":rank([d["unique_jobs"] for d in sampled], .95)}
    (OUT/"market_profile.json").write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")


def build_eval():
    packets = read_json(ROOT/"ai/inputs.json")
    dashboard = read_json(ROOT/"public/dashboard.json")
    output = []
    for v in dashboard["vacancies"]:
        vid = v["vacancy_id"]
        diagnosis = packets[vid]["diagnosis"]
        output.append(dict(vacancy_id=vid, packet_ref=f"ai/inputs.json#/{vid}", input_hash=packets[vid]["input_hash"],
                           expected_owner=diagnosis["responsibility"], allowed_action=diagnosis["employer_action"],
                           status=diagnosis["diagnostic_status"], primary=diagnosis["primary_metric"],
                           source_ids=list(packets[vid]["sources"]), secondary_signals=v["secondary_signals"],
                           required_limits=diagnosis["limitations"], platform_check=diagnosis["platform_action"]))
    (OUT/"evaluation_dataset.jsonl").write_text("".join(compact(x)+"\n" for x in output),encoding="utf-8")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--data",type=Path,help="full generated CSV directory")
    p.add_argument("--qwen-tokenizer",type=Path,help="local tokenizer.json; enables an offline retokenization")
    args = p.parse_args()
    if args.data:
        profile_market(args.data)
    if args.qwen_tokenizer:
        measure(args.qwen_tokenizer)
    build_eval()


if __name__ == "__main__":
    main()
