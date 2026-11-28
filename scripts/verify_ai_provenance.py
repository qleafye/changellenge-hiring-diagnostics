"""Replay the archived editorial decisions and validate their published evidence."""
import argparse
import hashlib
import json
from pathlib import Path

from prepare_insights import fingerprint, verify


ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT / "ai/provenance"


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def digest(value):
    return hashlib.sha256(value).hexdigest()


def canonical(value):
    return digest(json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode())


def file_hashes(path):
    # Git may check out the same reviewed text with LF or CRLF.
    lf = path.read_bytes().replace(b"\r\n", b"\n")
    return {digest(lf), digest(lf.replace(b"\n", b"\r\n"))}


def write(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def replay():
    packets = read(ROOT / "ai/inputs.json")
    candidates = read(ARCHIVE / "proposed-insights.json")
    review = read(ARCHIVE / "review-response.json")
    records = review["records"]
    if not (packets.keys() == candidates.keys() == records.keys()):
        raise ValueError("Наборы вакансий в пакете, проекте ответа и проверке различаются")
    reviewed_files = ("ai/inputs.json", "ai/prompt.md", "public/insights.json",
                      "ai/model-note.md", "ai/provenance/prompt.md")
    for name in reviewed_files:
        path = ARCHIVE / "proposed-insights.json" if name == "public/insights.json" else ROOT / name
        if review["input_files_sha256"][name] not in file_hashes(path):
            raise ValueError(f"Изменился вход редакторской проверки: {name}")
    history = read(ARCHIVE / "original-session.json")
    if digest(history["prompt"].encode()) != history["prompt_sha256"]:
        raise ValueError("Изменился архивный промпт")
    for entry in history["authored_responses"]:
        if digest(entry["tool_argument"].encode()) != entry["sha256"]:
            raise ValueError("Изменился исходный аргумент инструмента модели")
    verify(packets, candidates)
    final, validation = {}, {}
    for key, source in packets.items():
        record, candidate = records[key], candidates[key]
        packet_hash = fingerprint({k: v for k, v in source.items() if k != "input_hash"})
        if not (packet_hash == source["input_hash"] == record["input_hash"]
                and canonical(candidate) == record["candidate_hash"]):
            raise ValueError(f"{key}: результат относится к другому входу")
        reading = record["independent_reading"]
        if not record["reason"].strip() or not reading["text"].strip():
            raise ValueError(f"{key}: отсутствует содержательная оценка")
        if not reading["quote"] or reading["quote"] not in source["sources"].get(reading["source"], ""):
            raise ValueError(f"{key}: источник независимого чтения не подтверждает цитату")
        correction = record.get("correction", {})
        if record["decision"] == "accept" and not correction:
            final[key] = candidate
        elif record["decision"] == "reject" and set(correction) == {"hypothesis"} and correction["hypothesis"].strip():
            final[key] = {**candidate, **correction}
        else:
            raise ValueError(f"{key}: решение требует новой редакторской проверки")
        validation[key] = {"input_hash": packet_hash, "candidate_hash": canonical(candidate),
                           "review_hash": canonical(record), "decision": record["decision"],
                           "published_hash": canonical(final[key])}
    verify(packets, final)
    return final, validation


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--import-reviewed", action="store_true")
    args = parser.parse_args()
    final, validation = replay()
    for path, value in ((ROOT / "public/insights.json", final), (ARCHIVE / "validation.json", validation)):
        if args.import_reviewed:
            write(path, value)
        elif read(path) != value:
            raise ValueError(f"Архив редакторских решений не воспроизводит {path.name}")
    print(f"Verified {len(final)} input → response → publication chains")


if __name__ == "__main__":
    main()
