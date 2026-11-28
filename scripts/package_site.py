"""Package only employer-facing static files for deployment."""
import hashlib
import json
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory

from prepare_insights import verify


ROOT = Path(__file__).resolve().parents[1]
ASSETS = ("index.html", "app.css", "app.js", "display_copy.js", "changellenge-tokens.css",
          "logo-changellenge-dark.svg", "public/dashboard.json")


def main():
    destination = ROOT / "dist"
    reviews = ROOT / "public/insights.json"
    stamp = ROOT / "ai/reviewed-files.json"
    include_insights = False
    if stamp.exists() and reviews.exists():
        expected = json.loads(stamp.read_text(encoding="utf-8"))
        reviewed = ("public/dashboard.json", "public/insights.json", "ai/inputs.json")
        actual = {name: hashlib.sha256((ROOT / name).read_bytes().replace(b"\r\n", b"\n")).hexdigest()
                  for name in reviewed if (ROOT / name).is_file()}
        if actual == expected and len(actual) == len(reviewed):
            packets = json.loads((ROOT / "ai/inputs.json").read_text(encoding="utf-8"))
            insights = json.loads(reviews.read_text(encoding="utf-8"))
            verify(packets, insights)
            include_insights = True
    if not include_insights:
        print("AI review is absent or belongs to a different snapshot. Publishing numerical diagnostics.")
    with TemporaryDirectory(dir=ROOT) as staging:
        stage = Path(staging)
        for name in ASSETS + ("public/insights.json",):
            source = ROOT / name
            if name == "public/insights.json" and (not source.exists() or not include_insights):
                continue
            target = stage / name
            target.parent.mkdir(exist_ok=True)
            shutil.copy2(source, target)
        payload = json.loads((stage / "public/dashboard.json").read_text(encoding="utf-8"))
        if include_insights:
            for vacancy in payload["vacancies"]:
                packet = packets.get(vacancy["vacancy_id"])
                if packet:
                    vacancy["ai_input_hash"] = packet["input_hash"]
            (stage / "public/dashboard.json").write_text(
                json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        if not payload["vacancies"]:
            raise ValueError("Нет вакансий для публикации")
        if destination.exists():
            extra = {p.relative_to(destination).as_posix() for p in destination.rglob("*") if p.is_file()}
            extra -= set(ASSETS) | {"public/insights.json"}
            if extra:
                raise ValueError(f"В dist есть посторонние файлы: {sorted(extra)}")
            shutil.rmtree(destination)
        shutil.copytree(stage, destination)
    size = sum(p.stat().st_size for p in destination.rglob("*") if p.is_file())
    print(f"dist: {len(payload['vacancies'])} vacancies, {size:,} bytes")


if __name__ == "__main__":
    main()
