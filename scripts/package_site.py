"""Package only employer-facing static files for deployment."""
import hashlib
import json
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory


ROOT = Path(__file__).resolve().parents[1]
ASSETS = ("index.html", "app.css", "app.js", "changellenge-tokens.css",
          "logo-changellenge-dark.svg", "public/dashboard.json")


def main():
    destination = ROOT / "dist"
    stamp = ROOT / "ai/reviewed-dashboard.sha256"
    dashboard_hash = hashlib.sha256((ROOT / "public/dashboard.json").read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    include_insights = stamp.exists() and stamp.read_text(encoding="ascii").strip() == dashboard_hash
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
