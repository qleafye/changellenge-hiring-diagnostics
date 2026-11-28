"""Screen an independently generated batch without making any model calls."""
import argparse
import json
from pathlib import Path

from prepare_insights import verify
from profile_ai_economics import OUT, ROOT, read_json


def screen(responses):
    packets = read_json(ROOT / "ai/inputs.json")
    cases = [json.loads(line) for line in (OUT/"evaluation_dataset.jsonl").read_text(encoding="utf-8").splitlines()]
    schema = read_json(OUT/"output_schema.json")
    from jsonschema import Draft202012Validator
    validator = Draft202012Validator(schema)
    results = []
    for case in cases:
        vid = case["vacancy_id"]
        response = responses.get(vid)
        row = {"vacancy_id":vid, "valid_schema":False, "grounded_references_and_action":False}
        if response is not None:
            row["valid_schema"] = validator.is_valid(response)
            if row["valid_schema"]:
                try:
                    verify({vid:packets[vid]}, {vid:response})
                except (ValueError, KeyError, TypeError) as exc:
                    row["source_error"] = str(exc)
                else:
                    row["grounded_references_and_action"] = True
        results.append(row)
    return results


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("responses", type=Path, help="JSON object by vacancy_id")
    p.add_argument("--out",type=Path)
    args = p.parse_args()
    records = screen(read_json(args.responses))
    for field in ("valid_schema","grounded_references_and_action"):
        print(f"{field}: {sum(row[field] for row in records)}/{len(records)}")
    if args.out:
        args.out.write_text(json.dumps(records,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    raise SystemExit(0 if all(r["grounded_references_and_action"] for r in records) else 1)
