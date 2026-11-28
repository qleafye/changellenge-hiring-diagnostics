"""Exercise the packaged release in Chrome. Requires playwright and installed Chrome."""
import argparse
import json
import re
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from playwright.sync_api import expect, sync_playwright


ROOT = Path(__file__).resolve().parents[1]
GRADE_LABELS = {"intern": "Стажёр", "junior": "Младший", "middle": "Средний", "senior": "Старший"}
SEVERITY_LABELS = {"high": "Высокая", "medium": "Средняя", "low": "Низкая"}
EXPERIENCE_QUOTE = "Формальный уровень junior, при этом коммерческий опыт от 3 лет обязателен."
PERCENT_METRICS = {"delivery_rate", "serving_error_rate", "linked_ctr", "view_to_apply", "share_relevant", "apply_to_invite",
                   "relevant_invite_rate", "share_unprocessed_7d", "offer_accept", "invite_to_interview", "interview_to_offer",
                   "offer_to_hire", "remote_share", "share_status_known", "share_salary_above_range", "share_other_role",
                   "first_action_coverage"}


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def check_brief(brief, vacancy, insight=None):
    page = brief.page
    problem = brief.locator(".cl-brief__problem")
    key = vacancy["primary_metric"]
    actual = vacancy["actual_metrics"]
    market = vacancy["benchmark_metrics"]
    if key == "view_to_apply":
        detail = vacancy["metric_details"][key]
        conversion = format_value(page, detail["numerator"] / detail["denominator"], "percent")
        median = format_value(page, market[key], "percent")
        expect(problem).to_have_text(f"Отношение откликов к просмотрам составило {conversion} при медиане {median} у похожих вакансий.")
    elif vacancy["vacancy_id"] == "v0018":
        expect(problem).to_have_text("Недостаточно данных за период наблюдения.")
    else:
        expect(problem).to_have_text(vacancy["short_problem"])
    if vacancy.get("cause_with_evidence"):
        explanation = brief.locator(".cl-brief__explanation")
        expect(explanation).not_to_be_empty()
        assert not re.search(r"(?<![\d,])\d+\s*%", explanation.text_content()), vacancy["vacancy_id"]
        if key == "view_to_apply":
            if vacancy["vacancy_id"] == "v0007":
                expect(explanation).to_contain_text(f"{format_value(page, detail['numerator'])} отклика")
                expect(explanation).to_contain_text(f"{format_value(page, detail['denominator'])} просмотров")
            if vacancy["vacancy_id"] == "v0008":
                expect(explanation).to_contain_text("В тексте не указаны инструменты и формат работы.")
            if vacancy["vacancy_id"] == "v0009":
                expect(problem).to_contain_text("3,7 % при медиане 7,9 %")
                expect(explanation).to_contain_text("Для начинающего специалиста указан опыт от трёх лет.")
        elif key in PERCENT_METRICS:
            detail = vacancy["metric_details"][key]
            value = detail["numerator"] / detail["denominator"] if detail["denominator"] else actual[key]
            for rate in (value, market[key]):
                if rate is not None:
                    expect(explanation).to_contain_text(format_value(page, rate, "percent"))
        elif vacancy["vacancy_id"] == "v0016":
            for rate in (actual["delivery_rate"], market["delivery_rate"]):
                expect(explanation).to_contain_text(format_value(page, rate, "percent"))
        elif key == "median_hours_to_first_action":
            observed = vacancy["quality"]["responses_observed"]
            total = vacancy["funnel"]["applies"]
            expect(explanation).to_contain_text(f"Первое действие зарегистрировано у {observed} из {total} откликов")
            expect(explanation).to_contain_text(format_value(page, observed / total, "percent"))
        else:
            expect(explanation).to_contain_text(vacancy["cause_with_evidence"])
    if vacancy["primary_metric"] == "screening_quality_gap" and vacancy["confidence_level"] == "low":
        expect(brief.locator(".cl-brief__explanation")).to_contain_text(re.compile("(низкая уверенность|уверенность[^.]+низкая)", re.I))
    action = brief.locator(".cl-brief__notes dd")
    handoff = brief.locator(".cl-brief__handoff")
    if vacancy["status"] == "open" and vacancy.get("next_action"):
        refinement = (insight or {}).get("employer_action_refinement") or {}
        expect(action).to_have_count(1)
        expect(action).to_have_text(refinement.get("text") or vacancy["next_action"])
        if vacancy.get("platform_action") == vacancy["next_action"]:
            expect(brief.locator("dt")).to_have_text("Первое действие площадки")
        elif vacancy.get("employer_action") == vacancy["next_action"]:
            expect(brief.locator("dt")).to_have_text("Первое действие работодателя")
    else:
        expect(action).to_have_count(0)
    if vacancy["vacancy_id"] == "v0016" and vacancy["status"] == "open":
        expect(handoff).to_be_visible()
        expect(handoff).to_have_text(vacancy["employer_action"])
        expect(handoff.locator("a, button")).to_have_count(0)
    else:
        expect(handoff).to_have_count(0)


def check_description(page, vacancy, insight=None):
    disclosure = page.locator(".cl-description")
    original = disclosure.locator(".cl-description__original")
    expect(disclosure).not_to_have_attribute("open", "")
    expect(original).to_be_hidden()
    disclosure.locator("summary").click()
    expect(original).to_be_visible()
    source = vacancy["description"]
    expect(disclosure.get_by_role("heading", name=vacancy["role"], exact=True)).to_be_visible()
    expect(disclosure.get_by_text("Вилка зарплаты", exact=True)).to_be_visible()
    expect(disclosure.get_by_text("Формат работы", exact=True)).to_be_visible()
    highlights = {item["quote"]: item["text"] for item in (insight or {}).get("observations", [])
                  if item.get("highlight") is True and item["source"] == vacancy["vacancy_id"]}
    if vacancy["vacancy_id"] == "v0009":
        highlights.setdefault(EXPERIENCE_QUOTE, "В объявлении указан обязательный коммерческий опыт для уровня junior.")
    marked = original.locator("mark")
    expect(marked).to_have_count(len(highlights))
    assert set(marked.all_text_contents()) == highlights.keys()
    notes = disclosure.locator(".cl-description__notes")
    if highlights:
        expect(notes).to_be_visible()
        for fragment in marked.all():
            note_id = fragment.get_attribute("aria-describedby")
            expect(notes.locator(f'#{note_id}')).to_have_text(highlights[fragment.text_content()])
    else:
        expect(notes).to_be_hidden()
    assert original.text_content() == source, vacancy["vacancy_id"]
    page.evaluate("navigator.clipboard.writeText('До копирования')")
    disclosure.get_by_role("button", name="Скопировать описание").click()
    expect(disclosure.get_by_role("status")).to_have_text("Описание скопировано.")
    assert page.evaluate("navigator.clipboard.readText()") == source, vacancy["vacancy_id"]
    disclosure.locator("summary").click()


def format_value(page, value, unit="number"):
    return page.evaluate(
        "([value, unit]) => value === null ? 'Недостаточно данных' : new Intl.NumberFormat('ru-RU', "
        "{style: unit === 'percent' ? 'percent' : 'decimal', minimumFractionDigits: unit === 'percent' ? 1 : 0, "
        "maximumFractionDigits: 1}).format(Number(value))",
        [None if value is None else str(value), unit],
    )


def check_focused_metrics(page, vacancy):
    severity = page.locator(".cl-detail-severity")
    expect(severity.locator("dt")).to_have_text("Критичность проблемы")
    expected = SEVERITY_LABELS.get(vacancy["severity"], "Проблем не выявлено")
    if vacancy["diagnostic_status"] == "insufficient":
        expected = "Недостаточно данных"
    expect(severity.locator("dd")).to_have_text(expected)
    if vacancy["diagnostic_status"] == "insufficient":
        expect(page.locator(".cl-detail-heading .cl-diagnostic-status")).to_have_text(expected)
    expect(page.locator(".cl-detail-intro__meta")).to_contain_text(GRADE_LABELS[vacancy["grade"]])
    panel = page.locator(".cl-focus-metrics")
    expect(panel.get_by_role("heading", name="Ключевые метрики")).to_be_visible()
    assert 4 <= panel.locator("[data-focus-metric]").count() <= 6
    if vacancy["primary_metric"]:
        expect(panel.locator("[data-focus-metric]").first).to_have_attribute("data-focus-metric", vacancy["primary_metric"])
        expect(panel.locator("[data-focus-metric]").first.locator("small")).to_be_visible()
    for metric in panel.locator("[data-focus-metric]").all():
        key = metric.get_attribute("data-focus-metric")
        if key in PERCENT_METRICS:
            value = next((vacancy[section][key] for section in ("actual_metrics", "profile", "quality")
                          if key in vacancy.get(section, {}) and vacancy[section][key] is not None), None)
            expect(metric.locator("strong")).to_have_text(format_value(page, value, "percent"))
    if vacancy["diagnostic_status"] == "insufficient":
        expect(panel.locator('[data-focus-metric="observed_views"] strong')).to_have_text(format_value(page, vacancy["quality"]["days_observed"]))
        expect(panel.locator('[data-focus-metric="views"] strong')).to_have_text(format_value(page, vacancy["funnel"]["views"]))


def check_funnel(page, vacancy):
    disclosure = page.locator(".cl-metrics-funnel")
    expect(disclosure).to_have_attribute("open", "")
    expect(disclosure.locator("#funnel-label")).to_be_visible()
    expect(disclosure.locator("#evidence-label")).to_be_visible()
    assert disclosure.locator(".cl-detail-comparisons > section").first.get_attribute("aria-labelledby") == "funnel-label"
    assert page.locator(".cl-conclusion").bounding_box()["y"] < disclosure.bounding_box()["y"]
    disclosure.locator(":scope > summary").click()
    expect(disclosure.locator("#funnel-label")).to_be_hidden()
    disclosure.locator(":scope > summary").click()
    names = ["Показы", "Просмотры", "Отклики", "Приглашения", "Интервью", "Офферы", "Наймы"]
    rows = disclosure.locator("[data-stage]")
    expect(rows).to_have_count(len(names))
    for row, name in zip(rows.all(), names):
        expect(row.locator(".cl-funnel-row__stage")).to_contain_text(name)
        value = vacancy["funnel"][row.get_attribute("data-stage")]
        expect(row.locator(".cl-funnel-row__count")).to_contain_text(format_value(page, value))
    expect(rows.locator(".cl-funnel-row__rate")).to_have_count(0)
    expect(disclosure.get_by_text(f"Накопленные числа за {vacancy['age_days']} дн.", exact=False)).to_be_visible()
    methodology = disclosure.locator(".cl-funnel-methodology")
    expect(methodology).not_to_have_attribute("open", "")
    methodology.locator("summary").click()
    aligned = vacancy["quality"].get("view_sources_aligned") is not False
    coverage = "Просмотры по прямым ссылкам входят"
    if not aligned:
        coverage = "Связанные просмотры пока не измерены" if vacancy["funnel"]["linked_views"] is None else "учтены за разные дни"
    expect(disclosure.get_by_text(coverage, exact=False)).to_be_visible()
    expect(disclosure.get_by_text("Возможность показа возникает", exact=False)).to_be_visible()
    transitions = vacancy["funnel_transitions"]
    expect(disclosure.locator("[data-transition]")).to_have_count(len(transitions))
    for name, details in transitions.items():
        transition = disclosure.locator(f"[data-transition={name}]")
        expect(transition.locator(".cl-transition__value")).to_have_text(format_value(page, details["value"], "percent"))
        if details["numerator"] is not None and details["denominator"] is not None:
            basis = f"{format_value(page, details['numerator'])} из {format_value(page, details['denominator'])}"
            expect(transition.locator(".cl-transition__basis")).to_have_text(basis)
        expect(transition.get_by_text(details["definition"], exact=True)).to_be_visible()
        dates = transition.locator("time")
        expect(dates.first).to_have_attribute("datetime", details["period_start"])
        expect(dates.last).to_have_attribute("datetime", details["period_end"])
        expect(transition.get_by_text("Период с", exact=False)).not_to_contain_text("г..")
    cohorts = disclosure.locator(".cl-cohort-details")
    expect(cohorts).not_to_have_attribute("open", "")
    cohorts.locator("summary").click()
    expect(cohorts.locator(".cl-metric-card")).to_have_count(4)
    if vacancy["vacancy_id"] == "v0001":
        expect(disclosure.locator('[data-transition="invite_to_interview"] .cl-transition__basis')).to_have_text("8 из 11")
        cohort = cohorts.get_by_role("article").filter(has_text="Конверсия от приглашений к интервью за 21 день")
        expect(cohort.get_by_text("5 из 5 приглашений с полным периодом наблюдения", exact=True)).to_be_visible()
        expect(cohort.get_by_text("Окно наблюдения 21 дн.", exact=False)).to_be_visible()
    cohorts.locator("summary").click()
    if vacancy["funnel"].get("impressions") is None:
        expect(disclosure.locator("[data-stage=impressions]")).to_contain_text("Недостаточно данных")
    methodology.locator("summary").click()


def check_examples(page, vacancy):
    profile = page.locator(".cl-disclosures > details").filter(has=page.locator("#profile-label"))
    expect(profile).not_to_have_attribute("open", "")
    profile.locator("summary").first.click()
    experience = profile.locator(".cl-explicit-experience")
    if vacancy["vacancy_id"] == "v0009":
        expect(profile.get_by_text("Совпали по всем трём признакам", exact=True)).to_be_visible()
        expect(profile.get_by_text("Сравниваем профессию, уровень и стаж, типичный для этого уровня.", exact=True)).to_be_visible()
        expect(experience.get_by_text("В объявлении требуется минимум 3 года опыта.", exact=True)).to_be_visible()
        expect(experience.get_by_text("26 из 84", exact=True)).to_be_visible()
        expect(experience.get_by_text("1 из 29", exact=True)).to_be_visible()
        expect(experience.get_by_text("В анкетах указан общий стаж. Коммерческий опыт требует отдельного подтверждения.")).to_be_visible()
    if not vacancy["quality"].get("explicit_experience"):
        expect(experience).to_have_count(0)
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
        expect(card.get_by_text(GRADE_LABELS[example["grade"]], exact=True)).to_be_visible()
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


def reopen(page, url):
    page.goto(url)
    page.reload()


def check_checks(page, vacancy):
    checks = page.locator(".cl-checks")
    open_vacancy = vacancy["status"] == "open"
    cases = (
        ("theoretical_gap", "Разница с ориентиром"),
        ("projected_effect_7d", "Разница за 7 дней по тому же сценарию"),
        ("action_effect", "Измеренный эффект действия"),
    )
    if checks.count():
        expect(checks).not_to_have_attribute("open", "")
        for _, label in cases:
            expect(checks.get_by_role("heading", name=label, exact=True)).to_have_count(0)
        checks.locator("summary").click()
    for field, label in cases:
        target = page.get_by_role("heading", name=label, exact=True)
        if vacancy.get(field) is not None and (field == "theoretical_gap" or open_vacancy):
            expect(checks.locator(".cl-conclusion__impact").get_by_role("heading", name=label, exact=True)).to_be_visible()
        else:
            expect(target).to_have_count(0)
    if open_vacancy and vacancy.get("projected_effect_7d") is not None:
        expect(checks.locator(".cl-impact-value").filter(has_text=re.compile(r"^(Около|Меньше одного)"))).to_be_visible()
    if open_vacancy and vacancy.get("success_metric"):
        expect(checks.get_by_text("Что измерить после изменения", exact=True)).to_be_visible()
    if vacancy.get("candidates_needing_attention") is not None and vacancy["primary_metric"] in {"median_hours_to_first_action", "share_unprocessed_7d"}:
        expect(page.locator(".cl-queue-state__value")).to_have_text(str(vacancy["candidates_needing_attention"]))
    else:
        expect(page.locator(".cl-queue-state")).to_have_count(0)


def check_provenance(page, vacancy, insight):
    refinement = (insight or {}).get("employer_action_refinement")
    if vacancy["vacancy_id"] == "v0009":
        source = page.locator(".cl-conclusion .cl-action-source")
        expect(source.locator("blockquote")).to_be_visible()
        expect(source.locator("blockquote")).to_have_text(f"«{EXPERIENCE_QUOTE}»")
        expect(source.locator("figcaption")).to_have_text("Требование в описании вакансии")
        expect(page.locator(".cl-description")).not_to_have_attribute("open", "")
        source.get_by_role("button", name="Показать фрагмент в описании").click()
        expect(page.locator(".cl-description mark")).to_have_text(EXPERIENCE_QUOTE)
        expect(page.locator(".cl-description mark")).to_be_focused()
        assert page.locator(".cl-description__original").text_content() == vacancy["description"]
        return
    source = page.locator(".cl-action-source")
    if not refinement:
        expect(source.locator("blockquote")).to_have_count(0)
        return
    details = page.locator(".cl-disclosures > details").filter(has=source)
    expect(details).not_to_have_attribute("open", "")
    details.locator("summary").click()
    expect(source.locator("blockquote")).to_have_text(f'«{refinement["quote"]}»')
    expect(source.locator("figcaption")).to_have_text("Текст этой вакансии")
    source.get_by_role("button", name="Показать фрагмент в описании").click()
    marked = page.locator(".cl-description mark").filter(has_text=refinement["quote"])
    expect(marked).to_be_focused()


def check_company_charts(page, payload, screenshots):
    vacancies = payload["vacancies"]
    active = [row for row in vacancies if row["status"] == "open"]
    card = page.locator(".cl-company")
    expect(card.locator(".cl-company__total strong")).to_have_text(str(len(vacancies)))
    result_count = page.locator("#result-count")
    initial_count = f"Показано {len(active)} из {len(active)} открытых"
    expect(result_count).to_have_text(initial_count)
    assert 250 <= card.bounding_box()["height"] <= 320
    card.screenshot(path=screenshots / "company-overview.png")
    states = card.locator("[data-state]").evaluate_all("items => items.map(x => x.dataset.state)")
    distribution = dict.fromkeys(states, 0)
    for row in vacancies:
        distribution[row["diagnostic_status"] if row["status"] == "open" else "completed"] += 1
    assert sum(distribution.values()) == len(vacancies)
    for state, expected in distribution.items():
        button = card.locator(f'[data-state="{state}"]')
        expect(button.locator("b")).to_have_text(str(expected))
        button.click()
        expect(button).to_have_attribute("aria-pressed", "true")
        if state == "completed":
            expect(result_count).to_have_text(f"Завершены · Показано {expected} из {len(vacancies) - len(active)} завершённых")
        else:
            expect(result_count).to_contain_text(f"Показано {expected} из {len(active)} открытых")
        matches = [row for row in vacancies if (row["diagnostic_status"] if row["status"] == "open" else "completed") == state]
        found = page.locator("#vacancy-results [data-vacancy]").evaluate_all("rows => rows.map(x => x.dataset.vacancy)")
        assert set(found) == {row["vacancy_id"] for row in matches}
        if matches:
            link = page.locator("#vacancy-results [data-vacancy]").first
            link.click()
            page.go_back()
            expect(button).to_have_attribute("aria-pressed", "true")
        page.locator(".cl-clear-filter").click()
        expect(result_count).to_have_text(initial_count)
    arc = card.locator("svg [data-chart-state]").first
    first_state = arc.get_attribute("data-chart-state")
    arc.evaluate("""path => {
        const point = path.getPointAtLength(path.getTotalLength() / 2);
        const hit = new DOMPoint(point.x, point.y).matrixTransform(path.getScreenCTM());
        document.elementFromPoint(hit.x, hit.y).dispatchEvent(new MouseEvent('click', {bubbles:true}));
    }""")
    expect(card.locator(f'[data-state="{first_state}"]')).to_have_attribute("aria-pressed", "true")
    expect(arc).to_have_attribute("aria-pressed", "true")
    expect(arc).to_have_css("stroke-width", "21px")
    expect(arc).to_be_focused()
    arc.press("Space")
    expect(arc).to_have_attribute("aria-pressed", "false")
    expect(result_count).to_have_text(initial_count)
    arc.press("Enter")
    expect(arc).to_have_attribute("aria-pressed", "true")
    page.locator(".cl-clear-filter").click()
    previous_count = len(active) + 1
    for key in card.locator("[data-category]").evaluate_all("items => items.map(x => x.dataset.category)"):
        button = card.locator(f'[data-category="{key}"]')
        matches = [row for row in active if row["diagnostic_status"] in {"problem", "attention"} and
                   key in row.get("problem_categories", [row["problem_category"]])]
        assert len(matches) <= previous_count
        previous_count = len(matches)
        expect(button.locator("b")).to_have_text(str(len(matches)))
        button.focus()
        button.press("Enter")
        expect(button).to_have_attribute("aria-pressed", "true")
        expect(result_count).to_contain_text(f"Показано {len(matches)} из {len(active)} открытых")
        expect(button).to_be_focused()
        ids = page.locator("#vacancy-results [data-vacancy]").evaluate_all("rows => rows.map(x => x.dataset.vacancy)")
        assert set(ids) == {row["vacancy_id"] for row in matches}
        if matches:
            link = page.locator("#vacancy-results [data-vacancy]").first
            link.click()
            page.go_back()
            expect(link).to_be_focused()
        page.locator(".cl-clear-filter").click()


def check_lifecycle_states(page, url, payload, vacancies):
    views = (
        ([], "В портфеле пока нет вакансий"),
        ([vacancies["v0001"], vacancies["v0013"]], "Активных проблем нет"),
        ([vacancies["v0017"], vacancies["v0013"]], "Недостаточно данных"),
        ([vacancies["v0013"], vacancies["v0018"]], "Открытых вакансий нет"),
    )
    for rows, state in views:
        page.route("**/public/dashboard.json", lambda route: route.fulfill(json={**payload, "vacancies": rows}))
        reopen(page, url)
        expect(page.locator(".cl-priority").get_by_role("heading", name=state, exact=True)).to_be_visible()
        expect(page.locator(".cl-priority a")).to_have_count(0)
        history = page.locator(".cl-history")
        expect(history.locator(".cl-history__count")).to_have_text(str(sum(v["status"] != "open" for v in rows)))
        page.unroute("**/public/dashboard.json")


def check_company_category_overlap(page, url, payload, vacancies):
    first = {**vacancies["v0012"], "problem_categories": ["profile", "process", "profile"]}
    second = {**vacancies["v0011"], "problem_categories": ["process"]}
    closed = {**first, "vacancy_id": "example-closed", "status": "closed"}
    page.route("**/public/dashboard.json", lambda route: route.fulfill(json={**payload, "vacancies": [first, second, closed]}))
    reopen(page, url)
    company = page.locator(".cl-company")
    expect(company.locator(".cl-company__total strong")).to_have_text("3")
    expect(company.locator("[data-category=process] b")).to_have_text("2")
    expect(company.locator("[data-category=profile] b")).to_have_text("1")
    expect(company.locator("[data-state=completed] b")).to_have_text("1")
    company.locator("[data-category=profile]").click()
    expect(page.locator("#vacancy-results [data-vacancy]")).to_have_count(1)
    company.locator("[data-category=process]").click()
    expect(page.locator("#vacancy-results [data-vacancy]")).to_have_count(2)
    page.unroute("**/public/dashboard.json")


def check_insight_fallback(page, url, vacancy, insight):
    key = vacancy["vacancy_id"]
    variants = [None]
    if insight:
        variants.extend([
            {**insight, "input_hash": "previous-snapshot"},
            {**insight, "action": "Предшествующее действие"},
            {**insight, "responsibility": "platform"},
            {**insight, "observations": [{**insight["observations"][0], "quote": "Вымышленный фрагмент"}],
             "employer_action_refinement": {**insight["employer_action_refinement"], "quote": "Вымышленный фрагмент"}},
            {**insight, "observations": [{**insight["observations"][0], "source": "peer-v9999"}],
             "employer_action_refinement": {**insight["employer_action_refinement"], "source": "peer-v9999"}},
        ])
    for variant in variants:
        def substitute(route):
            if variant is None:
                route.fulfill(status=404, body="")
            else:
                route.fulfill(json={key: variant})

        page.route("**/public/insights.json", substitute)
        with page.expect_response("**/public/insights.json"):
            reopen(page, url + f"#vacancy/{key}")
        check_brief(page.locator(".cl-conclusion .cl-brief"), vacancy)
        expect(page.locator(".cl-description mark")).to_have_count(0)
        expect(page.locator(".cl-description__notes")).to_be_hidden()
        expect(page.locator(".cl-action-source blockquote")).to_have_count(0)
        expect(page.locator(".cl-description__original")).to_have_text(vacancy["description"])
        page.unroute("**/public/insights.json")


def check_requirement_without_insight(page, url, payload, vacancy):
    dashboard_path = "**/public/dashboard.json"
    insight_path = "**/public/insights.json"
    page.route(insight_path, lambda route: route.fulfill(status=404, body=""))
    reopen(page, url + "#vacancy/v0009")
    check_provenance(page, vacancy, None)
    page.unroute(insight_path)

    changed = {**vacancy, "description": vacancy["description"].replace(EXPERIENCE_QUOTE + " ", "")}
    page.route(dashboard_path, lambda route: route.fulfill(json={**payload, "vacancies": [changed]}))
    reopen(page, url + "#vacancy/v0009")
    expect(page.locator(".cl-conclusion .cl-action-source")).to_have_count(0)
    expect(page.locator(".cl-description mark")).to_have_count(0)
    assert page.locator(".cl-description__original").text_content() == changed["description"]
    page.unroute(dashboard_path)


def check_delayed_insight(page, url, vacancy, insight):
    if not insight:
        return
    key = vacancy["vacancy_id"]
    pending = []
    page.route("**/public/insights.json", lambda route: pending.append(route))
    page.goto(url + f"?case=delayed#vacancy/{key}", wait_until="domcontentloaded")
    description = page.locator(".cl-description")
    description.locator("summary").click()
    check_brief(page.locator(".cl-conclusion .cl-brief"), vacancy)
    expect(description.locator("mark")).to_have_count(0)
    pending[0].fulfill(json={key: insight})
    expect(description.locator("mark")).to_have_text(insight["employer_action_refinement"]["quote"])
    expect(description.locator(".cl-description__notes")).to_contain_text(insight["observations"][0]["text"])
    expect(description).to_have_attribute("open", "")
    expect(description.locator("summary")).to_be_focused()
    assert description.locator(".cl-description__original").text_content() == vacancy["description"]
    check_brief(page.locator(".cl-conclusion .cl-brief"), vacancy, insight)
    page.unroute("**/public/insights.json")


def check_clipboard_fallback(page, url, vacancy):
    reopen(page, url + f'#vacancy/{vacancy["vacancy_id"]}')
    description = page.locator(".cl-description")
    description.locator("summary").click()
    page.evaluate("""async () => {
        await navigator.clipboard.writeText('Начальное значение');
        navigator.clipboard.writeText = () => Promise.reject(new Error('Unavailable'));
    }""")
    button = description.locator("[data-copy-description]")
    button.click()
    expect(description.get_by_role("status")).to_have_text("Описание скопировано.")
    expect(button).to_be_focused()
    assert page.evaluate("navigator.clipboard.readText()") == vacancy["description"]
    page.evaluate("document.execCommand = () => false")
    button.click()
    expect(description.get_by_role("status")).to_have_text(
        "Не удалось скопировать. Выделите текст описания и скопируйте его вручную.")
    expect(button).to_be_focused()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--screenshots", type=Path, default=ROOT / ".qa")
    args = parser.parse_args()
    args.screenshots.mkdir(parents=True, exist_ok=True)
    site = ROOT / "dist"
    payload = json.loads((site / "public/dashboard.json").read_text(encoding="utf-8"))
    insight_path = site / "public/insights.json"
    insights = json.loads(insight_path.read_text(encoding="utf-8")) if insight_path.exists() else {}
    vacancies = {vacancy["vacancy_id"]: vacancy for vacancy in payload["vacancies"]}
    active = [vacancy for vacancy in vacancies.values() if vacancy["status"] == "open"]
    archived = [vacancy for vacancy in vacancies.values() if vacancy["status"] != "open"]
    http = ThreadingHTTPServer(("127.0.0.1", 0), partial(QuietHandler, directory=str(site)))
    threading.Thread(target=http.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{http.server_port}/"
    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(channel="chrome")
            context = browser.new_context(locale="ru-RU", permissions=["clipboard-read", "clipboard-write"])
            page = context.new_page()
            errors = []
            page.on("pageerror", lambda exc: errors.append(str(exc)))
            page.route("https://fonts.googleapis.com/**", lambda route: route.abort())
            page.goto(url)
            links = page.locator("#vacancy-results > .cl-vacancy-table-wrap .cl-table-link")
            history = page.locator(".cl-history")
            expect(links).to_have_count(len(active))
            expect(history).not_to_have_attribute("open", "")
            expect(history.locator(".cl-table-link")).to_have_count(len(archived))
            assert page.locator(".cl-shell-logo img").evaluate("img => img.complete && img.naturalWidth > 0")
            expect(page.locator(".cl-overview > h1 + .cl-priority")).to_be_visible()
            expect(page.locator(".cl-company__total strong")).to_have_text(str(len(vacancies)))
            expect(page.locator(".cl-score")).to_have_count(0)
            sizes = ((1440, 900), (1280, 800), (1101, 920), (1099, 920), (768, 1024),
                     (701, 920), (699, 920), (390, 844), (320, 667))
            priority = page.locator(".cl-priority a")
            spotlight_id = priority.get_attribute("href").removeprefix("#vacancy/")
            spotlight = vacancies[spotlight_id]
            assert spotlight["status"] == "open" and spotlight["diagnostic_status"] in {"problem", "attention"}
            assert spotlight_id in {"v0009", "v0011"}
            assert vacancies["v0009"]["priority_score"] == vacancies["v0011"]["priority_score"]
            expect(page.locator("#priority-label")).to_have_text("С чего можно начать?")
            for width, height in sizes:
                page.set_viewport_size({"width": width, "height": height})
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), width
                page.evaluate("window.scrollTo(0, 0)")
                check_brief(page.locator(".cl-priority .cl-brief"), spotlight, insights.get(spotlight_id))
                assert priority.bounding_box()["y"] + priority.bounding_box()["height"] <= height, width
                if width in (1440, 390, 320):
                    page.screenshot(path=args.screenshots / f"overview-{width}.png")
                priority.click()
                expect(page.locator(".cl-back-link").first).to_be_visible()
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), width
                action = page.locator(".cl-conclusion .cl-brief__notes dd")
                assert action.bounding_box()["y"] + action.bounding_box()["height"] <= height, width
                if width == 1440:
                    funnel_heading = page.locator("#funnel-label").bounding_box()
                    assert funnel_heading["y"] + funnel_heading["height"] <= height
                    assert page.locator(".cl-focus-metrics").bounding_box()["x"] > action.bounding_box()["x"]
                    page.screenshot(path=args.screenshots / "detail.png")
                page.go_back()
                expect(links).to_have_count(len(active))
            page.set_viewport_size({"width": 1280, "height": 800})
            check_company_charts(page, payload, args.screenshots)
            if history.get_attribute("open") is None:
                history.locator("summary").first.click()
            removed_row = history.locator('[data-vacancy="v0018"]')
            expect(removed_row.locator("xpath=../..")).to_contain_text("Снята")
            removed_row.click()
            expect(page.get_by_text("Снята", exact=True)).to_be_visible()
            page.locator(".cl-back-link").click()
            expect(history).to_have_attribute("open", "")
            expect(removed_row).to_be_focused()
            for width, height in ((1440, 900), (390, 844)):
                page.set_viewport_size({"width": width, "height": height})
                for vacancy_id, vacancy in vacancies.items():
                    insight = insights.get(vacancy_id)
                    page.goto(url)
                    expect(links).to_have_count(len(active))
                    if vacancy["status"] != "open" and history.get_attribute("open") is None:
                        history.locator("summary").first.click()
                    row = page.locator("tbody").filter(has=page.locator(f'[data-vacancy="{vacancy_id}"]'))
                    toggle = row.locator("[data-toggle-brief]")
                    toggle.click()
                    expect(toggle).to_have_attribute("aria-expanded", "true")
                    check_brief(row.locator(".cl-brief"), vacancy, insight)
                    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), (width, vacancy_id)
                    toggle.click()
                    expect(toggle).to_have_attribute("aria-expanded", "false")
                    row.locator(".cl-table-link").click()
                    expect(page.locator("h1")).to_have_text(vacancy["role"])
                    check_brief(page.locator(".cl-conclusion .cl-brief"), vacancy, insight)
                    check_focused_metrics(page, vacancy)
                    check_funnel(page, vacancy)
                    check_description(page, vacancy, insight)
                    check_provenance(page, vacancy, insight)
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
                    check_checks(page, vacancy)
                    visible = page.locator("main").inner_text()
                    assert not re.search(r"\b(?:review-\d+|(?:peer-)?v\d{4})\b", visible), vacancy_id
                    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), (width, vacancy_id)
                    if vacancy_id == "v0012":
                        description = page.locator(".cl-description")
                        if description.get_attribute("open") is None:
                            description.locator("summary").click()
                        description.screenshot(path=args.screenshots / f"description-{width}.png")
                    if vacancy_id == "v0017":
                        page.locator(".cl-applicant-examples > summary").scroll_into_view_if_needed()
                        page.screenshot(path=args.screenshots / f"applicant-examples-{width}.png")
                    page.reload()
                    expect(page.locator(".cl-back-link").first).to_be_visible()
            reopen(page, url + "#vacancy/v0011")
            response = page.locator(".cl-disclosures > details").filter(has=page.locator("#first-action-label"))
            expect(response).not_to_have_attribute("open", "")
            response.locator("summary").click()
            for label, value in (
                ("Отклики с первым действием в кабинете", "30"),
                ("Отклики без первого действия", "44"),
                ("Из них ждут 7 дней и дольше", "34"),
                ("Доля откликов с первым действием", "40,5 %"),
            ):
                expect(response.get_by_text(label, exact=True).locator("+ dd")).to_have_text(value)
            check_insight_fallback(page, url, vacancies["v0012"], insights.get("v0012"))
            check_requirement_without_insight(page, url, payload, vacancies["v0009"])
            check_delayed_insight(page, url, vacancies["v0012"], insights.get("v0012"))
            check_clipboard_fallback(page, url, vacancies["v0012"])
            page.goto(url + "#vacancy/missing")
            expect(page.get_by_role("heading", name="Вакансия не найдена")).to_be_visible()
            page.route("**/public/dashboard.json", lambda route: route.fulfill(status=503, body=""))
            reopen(page, url)
            retry = page.get_by_role("button", name="Повторить загрузку")
            expect(retry).to_be_visible()
            page.unroute("**/public/dashboard.json")
            retry.click()
            expect(links).to_have_count(len(active))
            check_lifecycle_states(page, url, payload, vacancies)
            check_company_category_overlap(page, url, payload, vacancies)
            assert not errors, errors
            browser.close()
            print(f"Verified {len(vacancies)} cards and original descriptions at desktop and mobile widths, "
                  f"{len(sizes)} viewports, lifecycle, filters, clipboard, provenance and AI fallback")
    finally:
        http.shutdown()
        http.server_close()


if __name__ == "__main__":
    main()
