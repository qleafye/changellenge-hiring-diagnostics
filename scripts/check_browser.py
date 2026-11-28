"""Exercise the packaged release in Chrome. Requires playwright and installed Chrome."""
import argparse
import json
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from playwright.sync_api import expect, sync_playwright


ROOT = Path(__file__).resolve().parents[1]


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def check_brief(brief, vacancy):
    expect(brief.locator(".cl-brief__problem")).to_have_text(vacancy["short_problem"])
    if vacancy.get("cause_with_evidence"):
        expect(brief).to_contain_text(vacancy["cause_with_evidence"])
    for key, label in (("employer_action", "Что можете сделать вы"),
                       ("platform_action", "Что проверить платформе")):
        term = brief.get_by_text(label, exact=True)
        if vacancy.get(key) and (key != "platform_action" or vacancy["responsibility"] != "employer"):
            expect(term).to_be_visible()
            expect(term.locator("+ dd")).to_have_text(vacancy[key])
        else:
            expect(term).to_have_count(0)
    assert brief.locator("dd").evaluate_all("nodes => nodes.every(el => el.textContent.trim())")


def check_funnel(page, vacancy):
    disclosure = page.locator(".cl-disclosures > details").first
    expect(disclosure).not_to_have_attribute("open", "")
    disclosure.locator("summary").click()
    names = ["Показы", "Просмотры", "Отклики", "Приглашения", "Интервью", "Офферы", "Наймы"]
    rows = disclosure.locator("[data-stage]")
    expect(rows).to_have_count(len(names))
    for row, name in zip(rows.all(), names):
        expect(row.locator(".cl-funnel-row__stage")).to_contain_text(name)
    views = disclosure.locator("[data-stage=views]")
    ctr = vacancy["actual_metrics"].get("linked_ctr")
    rendered_rate = page.evaluate(
        "value => value === null ? 'Нет данных' : "
        "new Intl.NumberFormat('ru-RU', {style: 'percent', maximumFractionDigits: 1}).format(value)",
        ctr,
    )
    expect(views.locator(".cl-funnel-row__rate")).to_contain_text(rendered_rate)
    expect(disclosure.get_by_text("Просмотры по прямым ссылкам входят", exact=False)).to_be_visible()
    if vacancy["funnel"].get("impressions") is None:
        expect(disclosure.locator("[data-stage=impressions]")).to_contain_text("Нет данных")


def check_examples(page, vacancy):
    profile = page.locator(".cl-disclosures > details").filter(has=page.locator("#profile-label"))
    expect(profile).not_to_have_attribute("open", "")
    profile.locator("summary").first.click()
    examples = profile.locator(".cl-applicant-examples")
    expect(examples).not_to_have_attribute("open", "")
    cards = examples.locator(".cl-applicant-list > li")
    if vacancy["applicant_examples"]:
        expect(cards.first).to_be_hidden()
    examples.locator("summary").first.click()
    expected = vacancy["applicant_examples"]
    expect(cards).to_have_count(len(expected))
    if not expected:
        expect(examples.get_by_text("В этом срезе нет откликов для показа.")).to_be_visible()
    else:
        expect(examples.locator("summary").first).to_have_text(f"Примеры откликов ({len(expected)})")
        expect(examples.get_by_text("Синтетическ", exact=False)).to_be_visible()
    applications = [card.get_attribute("data-application-ref") for card in cards.all()]
    assert applications == [example["application_ref"] for example in expected], vacancy["vacancy_id"]
    for card, example in zip(cards.all(), expected):
        role = example["role"]
        if role == "смежная":
            role = "Смежный профиль" + (" · " + example["adjacent_specialization"] if example.get("adjacent_specialization") else "")
        expect(card.get_by_role("heading", name=role, exact=True)).to_be_visible()
        expect(card.get_by_text(example["observed_status"], exact=True)).to_be_visible()
        expect(card.get_by_text(example["grade"].capitalize(), exact=True)).to_be_visible()
        expect(card.get_by_text("Опыт", exact=True).locator("+ dd")).to_contain_text(f"{example['experience_years']} ")
        if example.get("expected_salary") is not None:
            salary = page.evaluate("n => new Intl.NumberFormat('ru-RU').format(n)", example["expected_salary"])
            expect(card.get_by_text(f"{salary} ₽ / мес.", exact=True)).to_be_visible()
        for skill in example["skills"]:
            expect(card.locator(".cl-applicant-skills").get_by_text(skill, exact=True)).to_be_visible()
        for difference in example["differences"]:
            expect(card.get_by_text(difference, exact=True)).to_be_visible()
        if example.get("resume_summary"):
            resume = card.locator(".cl-resume")
            expect(resume).not_to_have_attribute("open", "")
            expect(resume.locator("p")).to_be_hidden()
            resume.locator("summary").press("Enter")
            expect(resume.locator("p")).to_have_text(example["resume_summary"])
            expect(resume.locator("p")).to_be_visible()
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            resume.locator("summary").click()
            expect(resume.locator("p")).to_be_hidden()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--screenshots", type=Path, default=ROOT / ".qa")
    args = parser.parse_args()
    args.screenshots.mkdir(parents=True, exist_ok=True)
    site = ROOT / "dist"
    payload = json.loads((site / "public/dashboard.json").read_text(encoding="utf-8"))
    vacancies = {vacancy["vacancy_id"]: vacancy for vacancy in payload["vacancies"]}
    http = ThreadingHTTPServer(("127.0.0.1", 0), partial(QuietHandler, directory=str(site)))
    threading.Thread(target=http.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{http.server_port}/"
    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(channel="chrome")
            page = browser.new_page(viewport={"width": 1440, "height": 960}, locale="ru-RU")
            errors = []
            page.on("pageerror", lambda exc: errors.append(str(exc)))
            page.route("https://fonts.googleapis.com/**", lambda route: route.abort())
            page.goto(url)
            links = page.locator(".cl-table-link")
            expect(links).to_have_count(len(vacancies))
            assert page.locator(".cl-shell-logo img").evaluate("img => img.complete && img.naturalWidth > 0")
            for width in (1440, 1101, 1099, 701, 699, 390, 320):
                page.set_viewport_size({"width": width, "height": 920})
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), width
                page.evaluate("window.scrollTo(0, 0)")
                if width in (1440, 390):
                    page.screenshot(path=args.screenshots / f"overview-{width}.png")
                priority = page.locator(".cl-priority a")
                spotlight = next(v for key, v in vacancies.items() if f"#vacancy/{key}" in priority.get_attribute("href"))
                check_brief(page.locator(".cl-priority .cl-brief"), spotlight)
                priority.click()
                expect(page.locator(".cl-back-link").first).to_be_visible()
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), width
                if width == 1440:
                    page.screenshot(path=args.screenshots / "detail.png")
                page.go_back()
                expect(links).to_have_count(len(vacancies))
            page.set_viewport_size({"width": 1280, "height": 900})
            for button in page.locator(".cl-filter").all():
                button.click()
                expect(button).to_have_attribute("aria-pressed", "true")
                if links.count():
                    filtered = links.count()
                    links.first.click()
                    page.go_back()
                    expect(links).to_have_count(filtered)
            page.goto(url)
            expect(links).to_have_count(len(vacancies))
            for width in (1440, 390):
                page.set_viewport_size({"width": width, "height": 920})
                for vacancy_id, vacancy in vacancies.items():
                    page.goto(url)
                    row = page.locator("tbody").filter(has=page.locator(f'[data-vacancy="{vacancy_id}"]'))
                    toggle = row.locator("[data-toggle-brief]")
                    toggle.click()
                    expect(toggle).to_have_attribute("aria-expanded", "true")
                    check_brief(row.locator(".cl-brief"), vacancy)
                    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), (width, vacancy_id)
                    toggle.click()
                    expect(toggle).to_have_attribute("aria-expanded", "false")
                    page.goto(url + f"#vacancy/{vacancy_id}")
                    expect(page.locator(".cl-back-link").first).to_be_visible()
                    expect(page.locator("h1")).to_have_text(vacancy["role"])
                    check_brief(page.locator(".cl-conclusion .cl-brief"), vacancy)
                    check_funnel(page, vacancy)
                    feedback = page.locator("details").filter(has=page.locator("#feedback-label")).first
                    expect(feedback).not_to_have_attribute("open", "")
                    feedback.locator("summary").first.click()
                    stats = vacancy["feedback_summary"]
                    expect(feedback.locator(".cl-feedback-count")).to_contain_text(f"Отзывов в срезе — {stats['review_count']}.")
                    if stats["respondent_count"] is not None and stats["applicant_count"] > 0:
                        expect(feedback.locator(".cl-feedback-count")).to_contain_text(f"{stats['respondent_count']} из {stats['applicant_count']}")
                    if stats["review_count"] == 0:
                        expect(feedback.get_by_text("По отзывам пока нельзя судить об опыте кандидатов.")).to_be_visible()
                    check_examples(page, vacancy)
                    for data, label in (
                        ("theoretical_gap", "Разница с ориентиром"),
                        ("projected_effect_7d", "Разница за 7 дней по тому же сценарию"),
                        ("candidates_needing_attention", "Кандидаты без решения в кабинете 7 дней и дольше"),
                    ):
                        heading = page.get_by_role("heading", name=label, exact=True)
                        if vacancy.get(data) is not None and (data == "theoretical_gap" or vacancy["status"] == "open"):
                            expect(heading).to_be_visible()
                        else:
                            expect(heading).to_have_count(0)
                    if vacancy.get("projected_effect_7d") is not None:
                        expect(page.locator(".cl-impact-value").filter(has_text="Около")).to_be_visible()
                    if vacancy["status"] != "open" or vacancy.get("action_effect") is None:
                        expect(page.get_by_text("Измеренный эффект действия", exact=True)).to_have_count(0)
                    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), (width, vacancy_id)
                    if vacancy_id == "v0017":
                        page.locator(".cl-applicant-examples > summary").scroll_into_view_if_needed()
                        page.screenshot(path=args.screenshots / f"applicant-examples-{width}.png")
                    page.reload()
                    expect(page.locator(".cl-back-link").first).to_be_visible()
            page.goto(url)
            page.locator(".cl-priority a").first.click()
            for section in page.locator(".cl-disclosures > details").all():
                section.locator("summary").first.click()
                expect(section).to_have_attribute("open", "")
            page.route("**/public/insights.json", lambda route: route.fulfill(status=404, body=""))
            page.reload()
            expect(page.locator(".cl-back-link").first).to_be_visible()
            page.goto(url + "#vacancy/missing")
            expect(page.get_by_role("heading", name="Вакансия не найдена")).to_be_visible()
            page.route("**/public/dashboard.json", lambda route: route.fulfill(status=503, body=""))
            page.goto(url)
            retry = page.get_by_role("button", name="Повторить загрузку")
            expect(retry).to_be_visible()
            page.unroute("**/public/dashboard.json")
            retry.click()
            expect(links).to_have_count(len(vacancies))
            empty_vacancy = {**spotlight, "applicant_examples": []}
            page.route("**/public/dashboard.json", lambda route: route.fulfill(json={**payload, "vacancies": [empty_vacancy]}))
            page.goto(url + f'#vacancy/{empty_vacancy["vacancy_id"]}')
            page.reload()
            check_examples(page, empty_vacancy)
            page.unroute("**/public/dashboard.json")
            page.route("**/public/dashboard.json", lambda route: route.fulfill(json={**payload, "vacancies": []}))
            page.goto(url)
            page.reload()
            expect(page.get_by_text("В портфеле пока нет вакансий").first).to_be_visible()
            assert not errors, errors
            browser.close()
            print(f"Verified {len(vacancies)} briefs, funnels and applicant examples at desktop and mobile widths, 7 widths, filters, history and empty states")
    finally:
        http.shutdown()
        http.server_close()


if __name__ == "__main__":
    main()
