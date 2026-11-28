"use strict";

const main = document.querySelector("#main-content");
const sliceInfo = document.querySelector("#slice-info");
const statusLabels = {
  problem: "Есть проблема",
  attention: "Требует внимания",
  normal: "В норме",
  insufficient: "Недостаточно данных",
};
const categories = {
  all: "Все",
  visibility: "Видимость",
  attraction: "Привлекательность",
  profile: "Профиль кандидатов",
  process: "Процесс найма",
};
const companyStates = { ...statusLabels, attention: "Требуют внимания", completed: "Завершены" };
const publication = { open: "Открыта", closed: "Закрыта наймом", withdrawn: "Снята" };
const formats = { office: "Офис", hybrid: "Гибрид", remote: "Удалённо" };
const grades = { intern: "Стажёр", junior: "Младший", middle: "Средний", senior: "Старший" };
const confidences = { high: "Высокая", medium: "Средняя", low: "Низкая" };
const responsibilityLabels = {
  employer: "Работодатель",
  platform: "Платформа",
  shared: "Работодатель и платформа",
  external: "Внешние условия",
  unknown: "Пока не определена",
};
const stages = [
  ["impressions", "Показы"], ["views", "Просмотры", "linked_ctr"],
  ["applies", "Отклики", "view_to_apply"], ["invites", "Приглашения", "apply_to_invite"],
  ["interviews", "Интервью", "invite_to_interview"], ["offers", "Офферы", "interview_to_offer"],
  ["hires", "Наймы", "offer_to_hire"],
];
const metricInfo = {
  impressions_per_day: ["Показы за день", "impressions", "активных дней с данными о показах", "impressions"],
  opportunities_per_day: ["Возможности показа за день", "opportunities", "активных дней с данными", "impressions"],
  delivery_rate: ["Доля показов среди подходящих выдач и рекомендаций", "percent", "подходящих выдач и рекомендаций", "impressions"],
  serving_error_rate: ["Доля сбоев при показе", "percent", "подходящих выдач и рекомендаций", "impressions"],
  linked_ctr: ["Доля показов, после которых открыли вакансию", "percent", "показов с учётом переходов", "views"],
  views_per_day: ["Просмотры за день", "views", "активных дней с данными", "views"],
  view_to_apply: ["Конверсия от просмотров к откликам", "percent", "просмотров с данными", "applies"],
  share_relevant: ["Доля откликов подходящего профиля", "percent", "резюме с ролью, уровнем и опытом", "applies"],
  apply_to_invite: ["Конверсия от откликов к приглашениям за 7 дней", "percent", "откликов старше 7 дней", "invites"],
  relevant_invite_rate: ["Доля приглашений среди рассмотренных подходящих резюме", "percent", "рассмотренных подходящих резюме", "invites"],
  median_hours_to_first_action: ["Медиана времени до первого действия рекрутера", "hours", "откликов с первым действием", "applies"],
  share_unprocessed_7d: ["Доля откликов без решения за 7 дней", "percent", "откликов старше 7 дней", "applies"],
  offer_accept: ["Доля принятых офферов среди известных решений", "percent", "офферов с известным решением", "hires"],
  invite_to_interview: ["Конверсия от приглашений к интервью за 21 день", "percent", "приглашений с полным периодом наблюдения", "interviews"],
  interview_to_offer: ["Конверсия от интервью к офферам за 7 дней", "percent", "интервью с полным периодом наблюдения", "offers"],
  offer_to_hire: ["Конверсия от офферов к наймам за 7 дней", "percent", "офферов с полным периодом наблюдения", "hires"],
  invite_to_interview_days: ["Медианное время от приглашения к интервью", "days", "зафиксированных переходов", "interviews"],
  interview_to_offer_days: ["Медианное время от интервью к офферу", "days", "зафиксированных переходов", "offers"],
  offer_to_hire_days: ["Медианное время от оффера к найму", "days", "зафиксированных переходов", "hires"],
  salary_midpoint: ["Середина зарплатного диапазона", "salary", "опубликованные диапазоны", null],
  remote_share: ["Возможность полностью удалённой работы", "percent", "вакансий с указанным форматом", null],
  share_status_known: ["Доля откликов с известным статусом", "percent", "откликов", null],
  share_salary_above_range: ["Доля кандидатов с ожиданиями выше вилки", "percent", "откликов с зарплатными ожиданиями", null],
  share_other_role: ["Доля резюме по другой профессии", "percent", "резюме с известным профилем", null],
  first_action_coverage: ["Доля откликов с первым действием", "percent", "всех откликов", "applies"],
  screening_quality_gap: ["Разница долей приглашений по оценке оформления резюме", "points", "резюме с оценкой оформления до 3", "invites"],
};
const supportingMetrics = {
  visibility: ["opportunities_per_day", "delivery_rate", "serving_error_rate", "linked_ctr"],
  attraction: ["linked_ctr", "view_to_apply", "salary_midpoint"],
  profile: ["share_salary_above_range", "view_to_apply"],
  process: ["share_unprocessed_7d", "median_hours_to_first_action", "apply_to_invite", "offer_accept"],
};
const focusMetrics = {
  visibility: ["opportunities_per_day", "impressions_per_day", "delivery_rate", "linked_ctr", "serving_error_rate"],
  attraction: ["view_to_apply", "views_per_day", "linked_ctr", "impressions_per_day", "salary_midpoint"],
  profile: ["share_relevant", "share_other_role", "share_salary_above_range", "relevant_invite_rate", "view_to_apply"],
  process: ["median_hours_to_first_action", "share_unprocessed_7d", "first_action_coverage", "apply_to_invite", "share_status_known"],
  screening_quality_gap: ["screening_quality_gap", "relevant_invite_rate", "apply_to_invite", "share_status_known", "share_relevant"],
  offer_accept: ["offer_accept", "interview_to_offer", "offer_to_hire", "apply_to_invite"],
  normal: ["impressions_per_day", "views_per_day", "view_to_apply", "share_relevant", "median_hours_to_first_action"],
};
const profileMetrics = [
  ["share_relevant", "Совпали по всем трём признакам"],
  ["share_overqualified", "Уровень выше указанного или стаж выше типичного"],
  ["share_underqualified", "Уровень ниже указанного или стаж ниже типичного"],
  ["share_other_role", "Другая профессия"],
];
const notAvailable = statusLabels.insufficient;
const number = new Intl.NumberFormat("ru-RU", { maximumFractionDigits: 1 });
const signed = new Intl.NumberFormat("ru-RU", { maximumFractionDigits: 1, signDisplay: "exceptZero" });
const percent = new Intl.NumberFormat("ru-RU", { style: "percent", minimumFractionDigits: 1, maximumFractionDigits: 1 });
const plural = new Intl.PluralRules("ru-RU");
const date = new Intl.DateTimeFormat("ru-RU", { day: "numeric", month: "long", year: "numeric", timeZone: "UTC" });

let dashboard;
let insights;
let activeRoute;
let historyExpanded = false;

if ("scrollRestoration" in history) history.scrollRestoration = "manual";

function escape(value) {
  return String(value ?? "").replace(/[&<>"']/g, (char) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  })[char]);
}

function count(value) {
  return Number.isFinite(value) ? number.format(value) : notAvailable;
}

function metricValue(value, unit) {
  if (!Number.isFinite(value)) return notAvailable;
  if (unit === "percent") return percent.format(value);
  const multiplier = { days: 24, points: 100 }[unit] ?? 1;
  const suffix = {
    hours: "ч", days: "ч", points: "п. п.", views: "просм. / день", impressions: "показов / день",
    opportunities: "выдач / день", salary: "₽ / мес.",
  }[unit];
  return [number.format(value * multiplier), suffix].filter(Boolean).join(" ");
}

function dateMarkup(value) {
  const iso = String(value ?? "").slice(0, 10);
  const parsed = new Date(`${iso}T00:00:00Z`);
  return Number.isNaN(parsed.valueOf()) ? notAvailable : `<time datetime="${escape(iso)}">${date.format(parsed)}</time>`;
}

function routeHash(category, id) {
  const path = id === undefined ? "vacancies" : `vacancy/${encodeURIComponent(id)}`;
  return `#${path}${category === "all" ? "" : `?category=${encodeURIComponent(category)}`}`;
}

function getRoute() {
  const [path, query = ""] = location.hash.slice(1).split("?", 2);
  const selected = new URLSearchParams(query).get("category");
  const category = (Object.hasOwn(categories, selected) || Object.hasOwn(companyStates, selected)) ? selected : "all";
  if (path === "vacancy" || path.startsWith("vacancy/")) {
    try {
      return { category, id: decodeURIComponent(path.slice("vacancy/".length)) };
    } catch {
      return { category, id: "" };
    }
  }
  return { category };
}

function diagnostic(value) {
  const status = Object.hasOwn(statusLabels, value) ? value : "insufficient";
  return `<span class="cl-diagnostic-status cl-status--${status}"><span class="cl-status-marker" aria-hidden="true"></span>${statusLabels[status]}</span>`;
}

function context(vacancy) {
  const age = Number.isFinite(vacancy.age_days) ? `${count(vacancy.age_days)} дн. в публикации` : "";
  return [grades[vacancy.grade] ?? vacancy.grade, vacancy.city, formats[vacancy.remote], age].filter(Boolean).map(escape).join(" / ");
}

function publicationLabel(vacancy) {
  return `<span class="cl-pub-state">${publication[vacancy.status] ?? notAvailable}</span>`;
}

function selectSpotlight(vacancies) {
  return vacancies.find((vacancy) => vacancy.status === "open" && hasSignal(vacancy) && vacancy.next_action?.trim());
}

function hasSignal(vacancy) {
  return ["problem", "attention"].includes(vacancy.diagnostic_status);
}

function currentInsight(vacancy) {
  const cached = insights?.[vacancy.vacancy_id];
  if (vacancy.ai_input_hash && cached?.input_hash === vacancy.ai_input_hash &&
      Object.hasOwn(cached, "action") && cached.action === vacancy.employer_action &&
      cached.responsibility === vacancy.responsibility) {
    return cached;
  }
}

function actionRefinement(vacancy) {
  if (vacancy.problem_category !== "profile" || !hasSignal(vacancy)) return;
  const refinement = currentInsight(vacancy)?.employer_action_refinement;
  if (!refinement || typeof refinement.text !== "string" || !refinement.text.trim() ||
      refinement.source !== vacancy.vacancy_id || !descriptionHighlights(vacancy).some(({ quote }) => quote === refinement.quote)) return;
  if (vacancy.status !== "open") return refinement.text.startsWith("При следующем открытии ") ? refinement : undefined;
  if (!["platform", "external"].includes(vacancy.responsibility) && vacancy.employer_action &&
      vacancy.next_action === vacancy.employer_action && !refinement.text.startsWith("При следующем открытии")) return refinement;
}

function firstAction(vacancy) {
  return actionRefinement(vacancy)?.text ?? vacancy.next_action;
}

function briefMarkup(vacancy) {
  const metric = vacancy.primary_metric;
  const definition = metricInfo[metric];
  const actual = vacancy.actual_metrics?.[metric];
  const peer = vacancy.benchmark_metrics?.[metric];
  const facts = definition && Number.isFinite(actual)
    ? `${definition[0]} составляет ${metricValue(actual, definition[1])}${Number.isFinite(peer) ? ` при ориентире ${metricValue(peer, definition[1])}` : ""}.`
    : vacancy.evidence?.[0];
  const problem = vacancy.short_problem || vacancy.headline;
  const explanation = vacancy.cause_with_evidence || facts;
  const weakScreening = metric === "screening_quality_gap" && vacancy.confidence_level === "low" &&
    !/уверенность/i.test(explanation ?? "");
  const action = vacancy.status === "open" ? firstAction(vacancy) : null;
  const handoff = action && vacancy.responsibility === "platform" && action === vacancy.platform_action ? vacancy.employer_action : null;
  let actionLabel = "Что дальше";
  if (vacancy.employer_action && vacancy.next_action === vacancy.employer_action) actionLabel = "Первое действие работодателя";
  if (vacancy.platform_action && vacancy.next_action === vacancy.platform_action) actionLabel = "Первое действие площадки";
  return `<div class="cl-brief">
    ${problem ? `<p class="cl-brief__problem">${escape(problem)}</p>` : ""}
    ${explanation ? `<p class="cl-brief__explanation">${escape(explanation)}${weakScreening ? ' <strong class="cl-brief__confidence">Низкая уверенность.</strong>' : ""}</p>` : ""}
    ${action ? `<dl class="cl-brief__notes"><div><dt>${actionLabel}</dt><dd data-brief-action="${escape(vacancy.vacancy_id)}">${escape(action)}</dd></div></dl>` : ""}
    ${handoff ? `<p class="cl-caption cl-brief__handoff">${escape(handoff)}</p>` : ""}
  </div>`;
}

function renderSpotlight(vacancies, category) {
  const vacancy = selectSpotlight(vacancies);
  if (!vacancy) {
    let headline = "Активных проблем нет";
    let detail = "По измеренным этапам открытых вакансий вмешательство не требуется.";
    if (!dashboard.vacancies.length) {
      headline = "В портфеле пока нет вакансий";
      detail = "Когда вакансии появятся, здесь будет виден первый шаг по активным проблемам.";
    } else if (!vacancies.length) {
      headline = category === "all" ? "Открытых вакансий нет" : "В этой категории нет открытых вакансий";
      detail = "Результаты завершённых вакансий доступны в истории.";
    } else if (vacancies.every(({ diagnostic_status }) => diagnostic_status === "insufficient")) {
      headline = statusLabels.insufficient;
      detail = "Подробности о доступных данных есть в карточке вакансии.";
    } else if (vacancies.some(hasSignal)) {
      headline = "Первое действие пока не определено";
      detail = "Данные по проблемным этапам доступны в карточках вакансий.";
    } else if (vacancies.some(({ diagnostic_status }) => diagnostic_status === "insufficient")) {
      detail = "Для части вакансий ещё нужны данные о трафике или статусах кандидатов.";
    }
    return `<section class="cl-priority cl-priority--quiet" aria-labelledby="priority-label"><div class="cl-priority__intro">
      <h2 class="cl-priority__role" id="priority-label">${headline}</h2><p>${detail}</p>
    </div></section>`;
  }
  const tied = Number.isFinite(vacancy.priority_score) && vacancies.some((other) =>
    other !== vacancy && other.status === "open" && hasSignal(other) && other.next_action?.trim() &&
    other.priority_score === vacancy.priority_score);
  return `<section class="cl-priority" aria-labelledby="priority-label">
    <div class="cl-priority__intro">
      <h2 class="cl-priority__label" id="priority-label">${tied ? "С чего можно начать?" : "С какой вакансии начать?"}</h2>
      <h3 class="cl-priority__role">${escape(vacancy.role)}</h3>
      <p class="cl-vacancy-context">${context(vacancy)}</p>
      <div class="cl-detail-intro__meta">${diagnostic(vacancy.diagnostic_status)}</div>
    </div>
    <div class="cl-priority__action">
      ${Object.hasOwn(categories, category) && category !== "all" && vacancy.problem_category !== category
        ? `<p class="cl-caption">В выбранной категории есть дополнительное отклонение. Ниже — главный вывод по вакансии.</p>` : ""}
      ${briefMarkup(vacancy)}
      <a class="cl-btn" href="${escape(routeHash(category, vacancy.vacancy_id))}">Разобрать вакансию <span aria-hidden="true">→</span></a>
    </div>
  </section>`;
}

function vacancyRow(vacancy, category) {
  const briefId = `brief-${encodeURIComponent(vacancy.vacancy_id)}`;
  return `<tbody role="rowgroup"><tr role="row" class="cl-vacancy-table__row">
    <td role="cell"><a class="cl-table-link" data-vacancy="${escape(vacancy.vacancy_id)}" href="${escape(routeHash(category, vacancy.vacancy_id))}">
      <strong>${escape(vacancy.role)}</strong><span class="cl-vacancy-context">${context(vacancy)}</span></a></td>
    <td role="cell"><span class="cl-table-label" aria-hidden="true">Диагностика</span>${diagnostic(vacancy.diagnostic_status)}</td>
    ${vacancy.status !== "open" ? `<td role="cell"><span class="cl-table-label" aria-hidden="true">Публикация</span>${publicationLabel(vacancy)}</td>` : ""}
    <td role="cell"><span class="cl-table-label" aria-hidden="true">Проблемный этап</span><span class="cl-table-stage">${escape(vacancy.affected_stage || "—")}</span></td>
    <td role="cell">
      <button type="button" class="cl-row-brief-toggle" aria-expanded="false" aria-controls="${escape(briefId)}" data-toggle-brief aria-label="Краткий вывод о вакансии ${escape(vacancy.role)} (${context(vacancy)})">Краткий вывод</button>
    </td>
    </tr><tr class="cl-vacancy-table__brief" role="row" id="${escape(briefId)}" hidden>
      <td role="cell" colspan="${vacancy.status === "open" ? 4 : 5}">${briefMarkup(vacancy)}</td>
    </tr></tbody>`;
}

function vacancyTable(vacancies, category, historical = false) {
  if (!vacancies.length) {
    return `<div class="cl-card cl-state">
      <p>${historical ? "Нет завершённых вакансий по выбранному фильтру." : "Нет открытых вакансий по выбранному фильтру."}</p>
      ${category !== "all" ? '<button class="cl-btn cl-btn--secondary" type="button" data-category="all">Показать все вакансии</button>' : ""}
    </div>`;
  }
  return `<div class="cl-table-wrap cl-vacancy-table-wrap">
    <table class="cl-table cl-vacancy-table" role="table" aria-labelledby="${historical ? "history-label" : "vacancies-label"}">
      <thead role="rowgroup"><tr role="row">
        <th role="columnheader" scope="col">Вакансия</th><th role="columnheader" scope="col">Диагностика</th>
        ${historical ? '<th role="columnheader" scope="col">Публикация</th>' : ""}<th role="columnheader" scope="col">Проблемный этап</th>
        <th role="columnheader" scope="col"><span class="cl-visually-hidden">Краткий вывод</span></th>
      </tr></thead>
      ${vacancies.map((vacancy) => vacancyRow(vacancy, category)).join("")}
    </table>
  </div>`;
}

function companyState(vacancy) {
  if (vacancy.status !== "open") return "completed";
  return Object.hasOwn(statusLabels, vacancy.diagnostic_status) ? vacancy.diagnostic_status : "insufficient";
}

function belongsToProblem(vacancy, category) {
  return vacancy.status === "open" && hasSignal(vacancy) &&
    (vacancy.problem_categories ?? [vacancy.problem_category]).includes(category);
}

function ringSector(key, label, value, total, offset, selected) {
  if (!value) return "";
  const attrs = `class="cl-state-segment cl-status--${key}" data-chart-state="${key}" fill="none" stroke-width="13"
      role="button" tabindex="0" aria-label="${label}, ${count(value)}" aria-pressed="${selected === key}" aria-controls="vacancy-results"`;
  if (value === total) return `<circle cx="60" cy="60" r="48" ${attrs}/>`;
  const point = (n) => {
    const angle = 2 * Math.PI * n / total - Math.PI / 2;
    return `${60 + 48 * Math.cos(angle)} ${60 + 48 * Math.sin(angle)}`;
  };
  return `<path d="M ${point(offset)} A 48 48 0 ${value > total / 2 ? 1 : 0} 1 ${point(offset + value)}" ${attrs}/>`;
}

function companyAdvice(problems, active) {
  const [first] = problems;
  if (!active.length) return "Сейчас у компании нет открытых вакансий.";
  if (active.every((vacancy) => vacancy.diagnostic_status === "insufficient")) return "Недостаточно данных, чтобы определить общие проблемы найма.";
  if (!first?.value) return "Среди открытых вакансий с достаточными данными общих проблем пока не видно.";
  if (first.value === 1) return "Каждая отмеченная категория встретилась в одной открытой вакансии. Начните с её рекомендации.";
  const leaders = problems.filter(({ value }) => value === first.value);
  const named = leaders.map(({ key }) => `«${categories[key]}»`).join(", ");
  const verb = leaders.length > 1 ? `Чаще всего встречаются ${named} — по` : `Чаще всего встречается ${named} —`;
  const matching = active.filter((vacancy) => belongsToProblem(vacancy, first.key));
  const onPlatform = leaders.length === 1 && matching.every(({ responsibility }) => responsibility === "platform");
  const action = onPlatform ? "Площадке стоит сопоставить ошибки выдачи этих вакансий." :
    "Сопоставьте этапы потерь в этих вакансиях и проверьте, есть ли у них общая причина.";
  return `${verb} ${first.value} из ${active.length} открытых вакансий. ${action}`;
}

function companyMarkup(vacancies, selected) {
  const active = vacancies.filter(({ status }) => status === "open");
  let offset = 0;
  const states = Object.entries(companyStates).map(([key, label]) => {
    const value = vacancies.filter((vacancy) => companyState(vacancy) === key).length;
    const arc = ringSector(key, label, value, vacancies.length, offset, selected);
    offset += value;
    return { key, label, value, arc };
  });
  const problems = Object.keys(categories).filter((key) => key !== "all").map((key) => ({
    key, value: active.filter((vacancy) => belongsToProblem(vacancy, key)).length,
  })).sort((a, b) => b.value - a.value);
  const max = Math.max(1, ...problems.map(({ value }) => value));
  return `<section class="cl-company cl-card" aria-labelledby="company-title">
    <h2 class="cl-section-title" id="company-title" tabindex="-1">Состояние найма в компании</h2>
    <div class="cl-company__charts">
      <div class="cl-company__distribution"><h3>Распределение вакансий</h3>
        <div class="cl-company__distribution-body"><div class="cl-company__donut">
          <svg viewBox="0 0 120 120" role="group" aria-label="Фильтр по состоянию на кольцевом графике"${Object.hasOwn(companyStates, selected) ? ' class="cl-company__ring--filtered"' : ""}><circle cx="60" cy="60" r="48" fill="none" stroke="var(--stroke-grey)" stroke-width="13" aria-hidden="true"/>${states.map(({ arc }) => arc).join("")}</svg>
          <div class="cl-company__total"><strong>${count(vacancies.length)}</strong><span>всего</span></div>
        </div><div class="cl-company__legend" role="group" aria-label="Фильтр по состоянию">${states.map(({ key, label, value }) => `
          <button type="button" class="cl-state-filter cl-status--${key}" data-state="${key}" aria-pressed="${selected === key}" aria-controls="vacancy-results">
            <span class="cl-status-marker" aria-hidden="true"></span><span>${label}</span><b>${count(value)}</b>
          </button>`).join("")}</div></div>
      </div>
      <div class="cl-company__issues"><h3>Основные проблемы найма</h3>
        <div class="cl-company__bars" role="group" aria-label="Фильтр по проблемам открытых вакансий">${problems.map(({ key, value }) => `
          <button type="button" class="cl-issue-filter" data-category="${key}" aria-pressed="${selected === key}" aria-controls="vacancy-results">
            <span>${categories[key]}</span><span class="cl-issue-track" aria-hidden="true"><span style="width:${value / max * 100}%"></span></span><b>${count(value)}</b>
          </button>`).join("")}</div>
        <p class="cl-company__advice">${companyAdvice(problems, active)}</p>
        <small>У одной вакансии может быть несколько разных проблем.</small>
      </div>
    </div>
  </section>`;
}

function renderOverview(category) {
  const vacancies = dashboard.vacancies;
  const archivedOnly = category === "completed";
  const filtered = category !== "all";
  const found = !filtered ? vacancies : vacancies.filter((vacancy) => Object.hasOwn(companyStates, category)
    ? companyState(vacancy) === category : belongsToProblem(vacancy, category));
  const active = found.filter(({ status }) => status === "open");
  const historical = found.filter(({ status }) => status !== "open");
  const allActive = vacancies.filter(({ status }) => status === "open").length;
  const label = companyStates[category] || categories[category];
  const shown = archivedOnly ? historical.length : active.length;
  const total = archivedOnly ? vacancies.length - allActive : allActive;
  const population = archivedOnly ? "завершённых" : "открытых";
  return `<div class="cl-overview">
    <h1 class="cl-h1 cl-view-title" tabindex="-1">Диагностика вакансий</h1>
    ${archivedOnly ? '<section class="cl-priority cl-priority--quiet"><div class="cl-priority__intro"><h2 class="cl-priority__role">Выбраны завершённые вакансии</h2><p>Их результаты доступны в истории под сводкой.</p></div></section>' : renderSpotlight(active, category)}
    ${companyMarkup(vacancies, category)}
    <section class="cl-vacancies" aria-labelledby="vacancies-label">
      <div class="cl-vacancies__heading"><h2 class="cl-section-title" id="vacancies-label">${archivedOnly ? "Завершённые вакансии" : "Вакансии в работе"}</h2>
        <p class="cl-caption" id="result-count" role="status">${filtered ? `${label} · ` : ""}Показано ${count(shown)} из ${count(total)} ${population}</p>
        ${filtered ? '<button type="button" class="cl-clear-filter" data-category="all">Сбросить фильтр</button>' : ""}
      </div>
      <div id="vacancy-results">
        ${archivedOnly ? "" : vacancyTable(active, category)}
        ${!filtered || archivedOnly ? `<details class="cl-disclosure cl-history"${archivedOnly || historyExpanded ? " open" : ""}>
          <summary id="history-label">История вакансий <span class="cl-history__count">${count(historical.length)}</span></summary>
          <div class="cl-disclosure__content">${vacancyTable(historical, category, true)}</div>
        </details>` : ""}
      </div>
    </section>
  </div>`;
}

function metricBasis(vacancy, key, details = vacancy.metric_details?.[key] ?? {}) {
  const [, unit, baseLabel] = metricInfo[key];
  let { numerator, denominator } = details;
  if (key === "salary_midpoint" && [vacancy.salary_from, vacancy.salary_to].every(Number.isFinite)) {
    return `Вилка ${count(vacancy.salary_from)}–${count(vacancy.salary_to)} ₽ / мес.`;
  }
  if (key === "first_action_coverage") {
    numerator = vacancy.quality?.responses_observed;
    denominator = vacancy.funnel?.applies;
  } else if (key === "share_other_role") {
    numerator = vacancy.quality?.profile_counts?.other;
    denominator = vacancy.metric_details?.share_relevant?.denominator;
  }
  if (key === "screening_quality_gap") {
    const { high, other } = vacancy.quality?.screening_subgroups ?? {};
    if (high && other) return `${count(high.invites)} из ${count(high.decisions)} и ${count(other.invites)} из ${count(other.decisions)}`;
  }
  if (!Number.isFinite(denominator)) return "";
  if (Number.isFinite(numerator)) {
    const measures = { impressions: "показов", views: "просмотров", opportunities: "возможностей показа" };
    if (Object.hasOwn(measures, unit)) return `${count(numerator)} ${measures[unit]} за ${count(denominator)} дн. с данными`;
    return `${count(numerator)} из ${count(denominator)} ${baseLabel}`;
  }
  if (key === "median_hours_to_first_action") {
    return `${count(denominator)} из ${count(vacancy.funnel?.applies)} откликов с первым действием`;
  }
  return `${count(denominator)} ${baseLabel}`;
}

function metricPeriod(details) {
  const period = details.period_start && details.period_end
    ? `Период с ${dateMarkup(details.period_start)} по ${dateMarkup(details.period_end)}` : "";
  const window = Number.isFinite(details.maturity_days)
    ? ` Окно наблюдения ${count(details.maturity_days)} дн.` : "";
  const measured = Number.isFinite(details.observed_days) ? ` Дней с данными ${count(details.observed_days)}.` : "";
  return `${period}${window}${measured}`.trim();
}

function focusMetricsMarkup(vacancy) {
  let rows;
  if (vacancy.diagnostic_status === "insufficient") {
    rows = [
      ["age", "Дней в публикации", count(vacancy.age_days), ""],
      ["observed_views", "Дни с учётом просмотров", count(vacancy.quality?.days_observed), `из ${count(vacancy.age_days)} дн. публикации`],
      ["views", "Измеренные просмотры", count(vacancy.funnel?.views), ""],
      ["applications", "Зарегистрированные отклики", count(vacancy.funnel?.applies), ""],
    ];
  } else {
    const keys = focusMetrics[vacancy.primary_metric] ?? focusMetrics[vacancy.problem_category] ?? focusMetrics.normal;
    rows = [...new Set([vacancy.primary_metric, ...keys])].filter((key) => Object.hasOwn(metricInfo, key)).slice(0, 6).map((key) => {
      const [label, unit] = metricInfo[key];
      const value = vacancy.actual_metrics?.[key] ?? vacancy.profile?.[key] ?? vacancy.quality?.[key];
      const details = vacancy.metric_details?.[key] ?? {};
      const basis = metricBasis(vacancy, key, details);
      const window = Number.isFinite(details.maturity_days) ? `окно ${count(details.maturity_days)} дн.` : "";
      return [key, label, metricValue(value, unit), [basis, window].filter(Boolean).join(" · ")];
    });
  }
  return `<aside class="cl-focus-metrics" aria-labelledby="focus-metrics-label">
    <h3 id="focus-metrics-label">Ключевые метрики</h3>
    <dl>${rows.map(([key, label, value, basis]) => `<div data-focus-metric="${key}"><dt>${label}</dt><dd><strong>${value}</strong>${basis ? `<small>${basis}</small>` : ""}</dd></div>`).join("")}</dl>
  </aside>`;
}

function compareMetric(vacancy, key) {
  const [label, unit] = metricInfo[key];
  const actual = vacancy.actual_metrics?.[key];
  const peer = vacancy.benchmark_metrics?.[key];
  const details = vacancy.metric_details?.[key] ?? {};
  const sample = details.benchmark_sample_size;
  const companies = details.benchmark_company_count;
  const segment = details.benchmark_segment;
  const limited = details.benchmark_reliability === "limited";
  const showDelta = ["percent", "points"].includes(unit) && Number.isFinite(actual) && Number.isFinite(peer);
  const base = metricBasis(vacancy, key, details);
  const period = metricPeriod(details);
  const segmentLabel = segment?.split(" · ").map((part) => grades[part] ?? formats[part] ?? part).join(", ");
  const screening = key === "screening_quality_gap" ? vacancy.quality?.screening_subgroups : null;
  const interval = [details.benchmark_p25, details.benchmark_p75].every(Number.isFinite)
    ? `${metricValue(details.benchmark_p25, unit)}–${metricValue(details.benchmark_p75, unit)}` : "";
  const expanded = details.benchmark_expanded_dimensions ?? [];
  const dimensionLabels = { remote: "формат работы", age: "срок публикации", grade: "уровень", city: "город" };
  const expandedLabels = Array.isArray(expanded) ? expanded.map((key) => dimensionLabels[key]).filter(Boolean) : [];
  return `<article class="cl-metric-card">
    <h3>${label}</h3>
    <dl class="cl-metric-compare">
      <div><dt>Факт</dt><dd>${metricValue(actual, unit)}</dd>${base ? `<small>${base}</small>` : ""}</div>
      <div><dt>Ориентир по похожим вакансиям</dt><dd>${metricValue(peer, unit)}</dd>
        ${Number.isFinite(sample) && Number.isFinite(companies) ? `<small>Вакансий ${count(sample)}, работодателей ${count(companies)}</small>` : ""}
      </div>
    </dl>
    ${showDelta ? `<p class="cl-metric-delta">Разница с ориентиром <strong>${signed.format((actual - peer) * 100)} п. п.</strong></p>` : ""}
    ${screening?.high && screening?.other ? `<p class="cl-comparison-note">Среди сопоставимых резюме приглашены ${count(screening.high.invites)} из ${count(screening.high.decisions)} в группе с высокой оценкой оформления и ${count(screening.other.invites)} из ${count(screening.other.decisions)} в другой группе.</p>` : ""}
    ${details.definition ? `<p class="cl-comparison-note">${escape(details.definition)}</p>` : ""}
    ${period ? `<p class="cl-comparison-note">${period}</p>` : ""}
    ${segmentLabel ? `<p class="cl-comparison-note">Сравнение по группе «${escape(segmentLabel)}».</p>` : ""}
    ${expandedLabels.length ? `<p class="cl-comparison-note">Для сравнения расширены условия подбора группы: ${expandedLabels.join(", ")}.</p>` : ""}
    ${interval && Number.isFinite(details.benchmark_zero_count) && Number.isFinite(sample) ? `<p class="cl-comparison-note">У ${count(details.benchmark_zero_count)} из ${count(sample)} вакансий просрочка равна нулю. У половины вакансий показатель в диапазоне ${interval}.</p>` : ""}
    ${Number.isFinite(details.coverage) && details.coverage < 1 ? `<p class="cl-comparison-note">Доля дней с данными ${percent.format(details.coverage)}.</p>` : ""}
    ${limited ? '<p class="cl-comparison-note">Группа меньше целевых 30 вакансий или 10 работодателей. Ориентир предварительный.</p>' : ""}
    ${!Number.isFinite(peer) && details.benchmark_reliability === "insufficient" ? '<p class="cl-comparison-note">Для ориентира нужна более широкая группа сопоставимых вакансий.</p>' : ""}
    ${details.eligible === false && Number.isFinite(actual) ? '<p class="cl-comparison-note">Объёма наблюдений по вакансии пока мало для вывода по этой метрике.</p>' : ""}
  </article>`;
}

function evidenceMarkup(vacancy) {
  const primary = vacancy.primary_metric;
  const supported = supportingMetrics[vacancy.problem_category] ?? [];
  const fallback = ["impressions_per_day", "linked_ctr", "view_to_apply", "share_relevant", "median_hours_to_first_action"];
  const known = (key) => Object.hasOwn(metricInfo, key) && Object.hasOwn(vacancy.actual_metrics ?? {}, key);
  const candidates = primary ? [primary, ...supported] : fallback;
  const metrics = [...new Set(candidates)].filter(known).slice(0, 4);
  return `<section class="cl-card cl-details-card" aria-labelledby="evidence-label">
    <h2 class="cl-section-title" id="evidence-label">Данные для вывода</h2>
    ${metrics.length ? `<div class="cl-metric-cards">${metrics.map((key) => compareMetric(vacancy, key)).join("")}</div>` : textList(vacancy.evidence)}
  </section>`;
}

function funnelRow([key, label], vacancy, max) {
  const value = vacancy.funnel?.[key];
  const affected = metricInfo[vacancy.primary_metric]?.[3] === key;
  const bar = max && Number.isFinite(value) ? Math.max(0, Math.min(100, 100 * value / max)) : 0;
  return `<div class="cl-funnel-row${affected ? " cl-funnel-row--affected" : ""}" data-stage="${key}">
    <span class="cl-funnel-row__stage">${label}${affected ? '<small>Проблемный этап</small>' : ""}</span>
    <span class="cl-progress cl-progress--muted" aria-hidden="true"><span class="cl-progress__bar" style="width:${bar}%"></span></span>
    <span class="cl-funnel-row__count"><span class="cl-visually-hidden">Количество </span>${count(value)}</span>
  </div>`;
}

function transitionMarkup(vacancy) {
  const transitions = stages.slice(1).map(([, label, key], index) => [stages[index][1], label, key])
    .filter(([, , key]) => vacancy.funnel_transitions?.[key]);
  if (!transitions.length) return "";
  return `<h3 class="cl-subtitle">Доли переходов за период публикации</h3>
    <div class="cl-transition-list">${transitions.map(([from, label, key]) => {
      const details = vacancy.funnel_transitions[key];
      const period = metricPeriod(details);
      return `<article class="cl-transition" data-transition="${key}">
        <div><h4>${from} → ${label.toLowerCase()}</h4><strong class="cl-transition__value">${metricValue(details.value, "percent")}</strong></div>
        ${Number.isFinite(details.numerator) && Number.isFinite(details.denominator) ? `<p class="cl-transition__basis">${count(details.numerator)} из ${count(details.denominator)}</p>` : ""}
        ${details.definition ? `<p class="cl-comparison-note">${escape(details.definition)}</p>` : ""}
        ${period ? `<p class="cl-comparison-note">${period}</p>` : ""}
      </article>`;
    }).join("")}</div>`;
}

function cohortMarkup(vacancy) {
  const cohort = ["apply_to_invite", "invite_to_interview", "interview_to_offer", "offer_to_hire"]
    .filter((key) => Number.isFinite(vacancy.metric_details?.[key]?.maturity_days));
  if (!cohort.length) return "";
  return disclosure("Диагностические когорты", `<p class="cl-comparison-note">В расчёт каждой доли входят кандидаты с полным окном наблюдения. Эти выборки используются при сравнении с похожими вакансиями.</p>
    <div class="cl-metric-cards">${cohort.map((key) => compareMetric(vacancy, key)).join("")}</div>`, "cl-cohort-details");
}

function descriptionItems(items) {
  return items.map(([label, value]) => `<div><dt>${label}</dt><dd>${value}</dd></div>`).join("");
}

function funnelMarkup(vacancy) {
  const funnel = vacancy.funnel ?? {};
  const max = Math.max(0, ...stages.map(([key]) => funnel[key]).filter(Number.isFinite));
  const trafficDays = vacancy.quality?.traffic_observed_days ?? {};
  const trafficBreakdown = [
    ["Связанные с показом просмотры", funnel.linked_views, trafficDays.linked_ctr],
    ["Просмотры по прямым ссылкам", funnel.direct_views, trafficDays.direct_views],
  ].filter(([, value]) => Number.isFinite(value));
  const times = ["median_hours_to_first_action", "invite_to_interview_days", "interview_to_offer_days", "offer_to_hire_days"]
    .filter((key) => Object.hasOwn(vacancy.actual_metrics ?? {}, key));
  const rejects = [
    ["rejected_screening", "Работодатель отказал на скрининге"], ["rejected_interview", "Работодатель отказал после интервью"],
    ["withdrawn", "Кандидат отозвал отклик"], ["offer_declined", "Кандидат отклонил оффер"],
  ].filter(([key]) => Object.hasOwn(funnel, key));
  const stage = vacancy.affected_stage;
  const partial = Number.isFinite(vacancy.data_coverage) && vacancy.data_coverage < 1;
  const mismatchedDays = vacancy.quality?.view_sources_aligned === false;
  const methodology = `
    ${transitionMarkup(vacancy)}
    <p class="cl-comparison-note">Возможность показа возникает, когда вакансия подходит для поиска или рекомендации. Показ засчитывается, когда карточка появилась в выдаче.</p>
    ${trafficBreakdown.length ? `<dl class="cl-reliability cl-traffic-breakdown">${descriptionItems(trafficBreakdown.map(([label, value, days]) =>
      [label, `${count(value)}${Number.isFinite(days) ? ` <small>за ${count(days)} дн. с данными</small>` : ""}`]))}</dl>` : ""}
    ${mismatchedDays ? `<p class="cl-comparison-note">${trafficBreakdown.length === 2 ? "Связанные и прямые просмотры учтены за разные дни. Общее число просмотров рассчитано отдельно." : "Связанные просмотры пока не измерены. Прямые просмотры учитываются отдельно."}</p>` :
      '<p class="cl-comparison-note">Переход от показа к просмотру учитывает связанные просмотры из поиска и рекомендаций. Просмотры по прямым ссылкам входят в общее число просмотров.</p>'}
    ${Number.isFinite(vacancy.quality?.post_invite_status_coverage) && vacancy.quality.post_invite_status_coverage < 0.7
      ? `<p class="cl-comparison-note">После приглашения известны статусы ${metricValue(vacancy.quality.post_invite_status_coverage, "percent")} откликов. В воронке видны зарегистрированные интервью, офферы и наймы.</p>` : ""}
    ${partial ? '<p class="cl-comparison-note">Переход к отклику рассчитан по дням с известным числом просмотров.</p>' : ""}
    ${times.length ? `<h3 class="cl-subtitle">Время переходов</h3><dl class="cl-reliability">${descriptionItems(times.map((key) => [metricInfo[key][0], metricValue(vacancy.actual_metrics[key], metricInfo[key][1])]))}</dl>` : ""}
    ${rejects.length ? `<h3 class="cl-subtitle">Отказы и отозванные отклики</h3><dl class="cl-reliability">${descriptionItems(rejects.map(([key, label]) => [label, count(funnel[key])]))}</dl>` : ""}`;
  return `<section class="cl-card cl-details-card" aria-labelledby="funnel-label">
    <h2 class="cl-section-title" id="funnel-label">Воронка найма</h2>
    <p class="cl-comparison-note">Накопленные числа за ${count(vacancy.age_days)} дн. публикации.</p>
    ${stage ? `<p class="cl-funnel-affected"><strong>Проблемный этап</strong> ${escape(stage)}</p>` : ""}
    <div class="cl-funnel-rows">
      <div class="cl-funnel-row cl-funnel-row--head" aria-hidden="true"><span>Этап</span><span></span><span>Всего</span></div>
      ${stages.map((stageInfo) => funnelRow(stageInfo, vacancy, max)).join("")}
    </div>
    ${disclosure("Переходы за период и методика", methodology, "cl-funnel-methodology")}
    ${cohortMarkup(vacancy)}
  </section>`;
}

function textList(items, className = "cl-evidence-list") {
  if (!Array.isArray(items) || !items.length) return "";
  return `<ul class="${className}">${items.map((item) => `<li>${escape(item)}</li>`).join("")}</ul>`;
}

function quoteSource(source, vacancy) {
  if (typeof source !== "string" || !source) return "";
  if (source === vacancy.vacancy_id) return "Текст этой вакансии";
  if (/^peer-v\d+$/.test(source)) return "Текст сопоставимой вакансии";
  if (/^review-\d+$/.test(source)) return "Отзыв кандидата";
  return "";
}

function sourcesFor(item, vacancy) {
  return [item, ...(Array.isArray(item.related_sources) ? item.related_sources : [])]
    .filter(({ quote, source }) => typeof quote === "string" && quote && quoteSource(source, vacancy));
}

function sourcedItems(items, vacancy) {
  return Array.isArray(items) ? items.filter((item) => item && typeof item.text === "string" && sourcesFor(item, vacancy).length) : [];
}

function quoteMarkup(quote, label) {
  return `<figure><blockquote>«${escape(quote)}»</blockquote><figcaption>${escape(label)}</figcaption></figure>`;
}

function renderQuote(item, vacancy) {
  return `<article class="cl-quote">
    <h3>${escape(item.text)}</h3>
    ${sourcesFor(item, vacancy).map(({ quote, source }) => quoteMarkup(quote, quoteSource(source, vacancy))).join("")}
  </article>`;
}

function feedbackMarkup(vacancy) {
  const cached = currentInsight(vacancy);
  const themes = sourcedItems(cached?.themes, vacancy);
  const observations = sourcedItems(cached?.observations, vacancy);
  const hypotheses = [...new Set([cached?.hypothesis, ...(vacancy.hypotheses ?? [])].filter(Boolean))];
  const summary = vacancy.feedback_summary ?? {};
  const counted = Number.isInteger(summary.review_count);
  const reach = Number.isFinite(summary.respondent_share)
    ? `Обратную связь оставили ${count(summary.respondent_count)} из ${count(summary.applicant_count)} откликнувшихся (${percent.format(summary.respondent_share)}).`
    : "Долю откликнувшихся, оставивших отзыв, определить нельзя.";
  const cited = new Set(themes.flatMap((item) => sourcesFor(item, vacancy)).map(({ source }) => source));
  const excerpts = (summary.excerpts ?? []).filter(item => !cited.has(item.source));
  return `<h2 class="cl-section-title" id="feedback-label">Обратная связь кандидатов</h2>
    <p class="cl-feedback-count">${counted ? `Отзывов в срезе — ${count(summary.review_count)}. ` : ""}${escape(reach)}</p>
    <p class="cl-muted">${summary.review_count === 0 ? "По отзывам пока нельзя судить об опыте кандидатов." : "Отзывы добровольные. Опыт тех, кто решил ответить, может отличаться от опыта остальных кандидатов."}</p>
    ${themes.length ? `<div class="cl-quotes">${themes.map((item) => renderQuote(item, vacancy)).join("")}</div>` : ""}
    ${excerpts.length ? `<details class="cl-disclosure"><summary>Прочитать выдержки из отзывов</summary><div class="cl-quotes">${excerpts.map(item => `<figure class="cl-quote"><blockquote>«${escape(item.text)}»</blockquote><figcaption>${dateMarkup(item.date)}</figcaption></figure>`).join("")}</div></details>` : ""}
    ${observations.length ? `<div class="cl-hypotheses"><h3>Сравнение описаний вакансий</h3><div class="cl-quotes">${observations.map((item) => renderQuote(item, vacancy)).join("")}</div></div>` : ""}
    ${hypotheses.length ? `<div class="cl-hypotheses"><h3>${hypotheses.length === 1 ? "Гипотеза" : "Гипотезы"}</h3>${hypotheses.length === 1 ? `<p>${escape(hypotheses[0])}</p>` : textList(hypotheses)}</div>` : ""}`;
}

function applicantExample(example) {
  const role = example.role === "смежная"
    ? `Смежный профиль${example.adjacent_specialization ? ` · ${example.adjacent_specialization}` : ""}`
    : example.role || "Специализация не указана";
  const years = example.experience_years;
  const experience = Number.isFinite(years) ? `${count(years)} ${{ one: "год", few: "года", many: "лет", other: "года" }[plural.select(years)]}` : "";
  const fields = [
    ["Уровень", escape(grades[example.grade] ?? example.grade)],
    ["Опыт", experience],
    ["Ожидания до вычета налогов", Number.isFinite(example.expected_salary) ? metricValue(example.expected_salary, "salary") : ""],
    ["Статус отклика", escape(example.observed_status)],
  ].filter(([, value]) => value);
  const skills = textList(example.skills, "cl-applicant-skills");
  const differences = textList(example.differences);
  return `<li class="cl-applicant-example" data-application-ref="${escape(example.application_ref)}">
    <div class="cl-applicant-example__heading">
      <h4>${escape(role)}</h4>
      ${example.applied_at ? `<p class="cl-caption">${dateMarkup(example.applied_at)}</p>` : ""}
    </div>
    ${fields.length ? `<dl class="cl-applicant-fields">${descriptionItems(fields)}</dl>` : ""}
    ${skills ? `<div><h5>Навыки</h5>${skills}</div>` : ""}
    ${differences ? `<div><h5>Сравнение с вакансией</h5>${differences}</div>` : ""}
    ${example.resume_summary ? `<details class="cl-disclosure cl-resume"><summary>Открыть резюме</summary><p>${escape(example.resume_summary)}</p></details>` : ""}
  </li>`;
}

function applicantExamples(vacancy) {
  const examples = vacancy.applicant_examples ?? [];
  const note = examples.length === 1 ? "Синтетический отклик из текущего среза."
    : "Синтетические примеры показывают разные профессиональные профили.";
  return `<details class="cl-disclosure cl-applicant-examples">
    <summary>Примеры откликов${examples.length ? ` (${count(examples.length)})` : ""}</summary>
    <div class="cl-disclosure__content">
      ${examples.length ? `<p class="cl-caption">${note} Доли по общей выборке указаны выше.</p>
        <ul class="cl-applicant-list">${examples.map(applicantExample).join("")}</ul>`
        : '<p class="cl-muted">В этом срезе нет откликов для показа.</p>'}
    </div>
  </details>`;
}

function profileMarkup(vacancy) {
  const profile = vacancy.profile ?? {};
  const n = profile.n_applies ?? vacancy.funnel?.applies;
  const salary = profile.share_salary_above_range;
  const available = profileMetrics.filter(([key]) => Number.isFinite(profile[key]));
  const profileCounts = vacancy.quality?.profile_counts ?? {};
  const experience = vacancy.quality?.explicit_experience;
  const years = experience?.minimum_years;
  const yearLabel = { one: "год", few: "года", many: "лет", other: "года" }[plural.select(years)];
  const salaryCount = vacancy.quality?.salary_above_range_count;
  const salaryBase = vacancy.metric_details?.share_salary_above_range?.denominator;
  const profileBase = vacancy.metric_details?.share_relevant?.denominator;
  const countKeys = { share_relevant: "relevant", share_overqualified: "over", share_underqualified: "under", share_other_role: "other" };
  const salaryRange = [vacancy.salary_from, vacancy.salary_to].every(Number.isFinite)
    ? `${count(vacancy.salary_from)}–${count(vacancy.salary_to)} ₽ / мес.` : "";
  return `<section class="cl-card cl-details-card" aria-labelledby="profile-label">
    <h2 class="cl-section-title" id="profile-label">Профиль кандидатов</h2>
    ${Number.isFinite(n) ? `<p class="cl-muted">Откликов в выборке <strong>${count(n)}</strong></p>` : ""}
    ${available.length ? '<p class="cl-caption">Сравниваем профессию, уровень и стаж, типичный для этого уровня.</p>' : ""}
    ${available.length ? `<dl class="cl-profile-grid">${descriptionItems(available.map(([key, label]) => {
      const profiles = profileCounts[countKeys[key]];
      const context = Number.isFinite(profiles) && Number.isFinite(profileBase) ? `<small>${count(profiles)} из ${count(profileBase)}</small>` : "";
      return [label, `${metricValue(profile[key], "percent")}${context}`];
    }))}</dl>` : ""}
    ${Number.isFinite(years) ? `<section class="cl-explicit-experience" aria-labelledby="experience-minimum-label">
      <h3 class="cl-subtitle" id="experience-minimum-label">Минимальный стаж в объявлении</h3>
      <p>В объявлении требуется минимум ${count(years)} ${yearLabel} опыта.</p>
      <dl class="cl-reliability">${descriptionItems([
        ["Достигли минимума среди всех анкет с известным стажем", `${count(experience.meets)} из ${count(experience.observed)}`],
        ["Достигли минимума среди анкет с той же профессией и уровнем", `${count(experience.profile_meets)} из ${count(experience.profile_observed)}`],
      ])}</dl>
      <p class="cl-caption">В анкетах указан общий стаж. Коммерческий опыт требует отдельного подтверждения.</p>
    </section>` : ""}
    ${Number.isFinite(profileCounts.unknown) && profileCounts.unknown > 0 ? `<p class="cl-caption">Откликов без данных для сравнения профиля ${count(profileCounts.unknown)}.</p>` : ""}
    ${Number.isFinite(salary) ? `<dl><div class="cl-profile-salary"><dt>Зарплатные ожидания выше диапазона</dt><dd>${metricValue(salary, "percent")}${Number.isFinite(salaryCount) && Number.isFinite(salaryBase) ? `<small>У ${count(salaryCount)} из ${count(salaryBase)} с указанными ожиданиями</small>` : ""}</dd>${salaryRange ? `<small>Диапазон вакансии ${salaryRange}</small>` : ""}</div></dl>` : ""}
    ${!available.length && !Number.isFinite(salary) ? '<p class="cl-muted">Нет данных о квалификации и зарплатных ожиданиях откликнувшихся.</p>' : ""}
    ${applicantExamples(vacancy)}
  </section>`;
}

function reliabilityMarkup(vacancy) {
  const daysObserved = vacancy.quality?.days_observed;
  const age = vacancy.age_days;
  const stageCoverage = vacancy.quality?.post_invite_status_coverage;
  const coverageDetails = Number.isFinite(daysObserved) && Number.isFinite(age) ? ` (${count(daysObserved)} из ${count(age)} дн.)` : "";
  const evidence = textList(vacancy.responsibility_evidence);
  const missing = textList(vacancy.additional_data_required);
  return `<section class="cl-card cl-details-card" aria-labelledby="reliability-label">
    <h2 class="cl-section-title" id="reliability-label">Надёжность вывода</h2>
    <dl class="cl-reliability">
      ${descriptionItems([
        ["Уверенность вывода", confidences[vacancy.confidence_level]],
        vacancy.responsibility === "external"
          ? ["Внешний фактор", "Спрос на специалистов этого профиля"]
          : ["Кому доступна проверка", hasSignal(vacancy) ? responsibilityLabels[vacancy.responsibility] : null],
        ["Дни с учётом просмотров", Number.isFinite(vacancy.data_coverage) ? metricValue(vacancy.data_coverage, "percent") + coverageDetails : null],
        ["Известны статусы после приглашения", Number.isFinite(stageCoverage) ? metricValue(stageCoverage, "percent") : null],
      ].filter(([, value]) => value))}
    </dl>
    ${evidence ? `<h3 class="cl-subtitle">Что указывает на зону ответственности</h3>${evidence}` : ""}
    ${missing ? `<h3 class="cl-subtitle">Каких данных не хватает</h3>${missing}` : ""}
    ${textList(vacancy.limitations, "cl-limitations-list")}
    <div class="cl-action-source" data-action-source>${actionSourceMarkup(vacancy)}</div>
  </section>`;
}

function actionSourceMarkup(vacancy) {
  const refinement = actionRefinement(vacancy);
  if (!refinement) return "";
  return `<h3 class="cl-subtitle">${vacancy.status === "open" ? "Источник первого действия" : "Урок из публикации"}</h3>
    ${vacancy.status === "open" ? "" : `<p>${escape(refinement.text)}</p>`}
    <div class="cl-quote">${quoteMarkup(refinement.quote, quoteSource(refinement.source, vacancy))}</div>
    ${descriptionQuoteLink(refinement.quote)}`;
}

function descriptionQuoteLink(quote) {
  return `<button class="cl-row-brief-toggle" type="button" data-show-description="${escape(quote)}">Показать фрагмент в описании</button>`;
}

function experienceHighlight(vacancy) {
  const years = vacancy.quality?.explicit_experience?.minimum_years;
  if (vacancy.status !== "open" || !hasSignal(vacancy) || vacancy.problem_category !== "attraction" ||
      vacancy.grade !== "junior" || vacancy.responsibility !== "employer" || !vacancy.next_action ||
      vacancy.next_action !== vacancy.employer_action || !Number.isInteger(years) || years < 3) return;
  const phrase = new RegExp(`(?:опыт|стаж)\\s+от\\s+${years}\\s+лет\\s+обязателен`, "iu");
  const quote = vacancy.description?.match(/[^.!?\r\n]+[.!?]?/gu)?.map((sentence) => sentence.trim())
    .find((sentence) => phrase.test(sentence));
  if (quote) return { quote, text: "В объявлении указан обязательный коммерческий опыт для уровня junior." };
}

function requirementSourceMarkup(vacancy) {
  const requirement = experienceHighlight(vacancy);
  if (!requirement) return "";
  return `<div class="cl-action-source cl-action-source--inline">
    ${quoteMarkup(requirement.quote, "Требование в описании вакансии")}
    ${descriptionQuoteLink(requirement.quote)}
  </div>`;
}

function descriptionHighlights(vacancy) {
  const original = vacancy.description;
  if (typeof original !== "string") return [];
  const observations = currentInsight(vacancy)?.observations;
  const cited = Array.isArray(observations) ? observations.filter((item) => item?.highlight === true && item.source === vacancy.vacancy_id &&
    typeof item.text === "string" && item.text.trim() && typeof item.quote === "string" && item.quote.trim()) : [];
  const requirement = experienceHighlight(vacancy);
  if (requirement && !cited.some(({ quote }) => quote === requirement.quote)) cited.push(requirement);
  const ranges = cited
    .map(({ text, quote }) => ({ text, quote, start: original.indexOf(quote) })).filter(({ start }) => start !== -1);
  ranges.sort((a, b) => a.start - b.start || b.quote.length - a.quote.length);
  const nonOverlapping = [];
  let end = 0;
  for (const range of ranges) {
    if (range.start < end) continue;
    nonOverlapping.push(range);
    end = range.start + range.quote.length;
  }
  return nonOverlapping;
}

function originalDescriptionMarkup(vacancy) {
  const original = vacancy.description;
  if (typeof original !== "string") return "";
  const originalText = (value) => escape(value).replaceAll("\r", "&#13;");
  let cursor = 0;
  let markup = "";
  for (const [index, { start, quote }] of descriptionHighlights(vacancy).entries()) {
    markup += `${originalText(original.slice(cursor, start))}<mark tabindex="-1" aria-describedby="description-note-${index}">${originalText(quote)}</mark>`;
    cursor = start + quote.length;
  }
  return markup + originalText(original.slice(cursor));
}

function descriptionNotesMarkup(vacancy) {
  const highlights = descriptionHighlights(vacancy);
  if (!highlights.length) return "";
  return `<h3 class="cl-subtitle">Что видно в выделенном тексте</h3>
    ${highlights.map(({ text }, index) => `<p id="description-note-${index}">${escape(text)}</p>`).join("")}`;
}

function descriptionMarkup(vacancy) {
  const salary = [vacancy.salary_from, vacancy.salary_to].every(Number.isFinite)
    ? `${count(vacancy.salary_from)}–${count(vacancy.salary_to)} ₽ / мес.` : notAvailable;
  return `<section class="cl-card cl-details-card" aria-label="Исходный текст вакансии">
    <h2 class="cl-section-title">${escape(vacancy.role)}</h2>
    <dl class="cl-reliability">${descriptionItems([["Вилка зарплаты", salary], ["Формат работы", formats[vacancy.remote] ?? notAvailable]])}</dl>
    ${typeof vacancy.description === "string" && vacancy.description.length ? `
      <div class="cl-description__original">${originalDescriptionMarkup(vacancy)}</div>
      <div class="cl-description__notes">${descriptionNotesMarkup(vacancy)}</div>
      <div class="cl-description__controls"><button type="button" class="cl-btn cl-btn--secondary" data-copy-description>Скопировать описание</button>
        <p class="cl-caption cl-description__feedback" role="status"></p></div>` : '<p class="cl-muted">В срезе нет текста описания.</p>'}
  </section>`;
}

function secondaryMarkup(vacancy) {
  const signals = (vacancy.secondary_signals ?? []).filter((signal) => Object.hasOwn(metricInfo, signal.metric));
  if (!signals.length) return "";
  return `<section class="cl-card cl-details-card" aria-labelledby="secondary-label">
    <h2 class="cl-section-title" id="secondary-label">Дополнительные сигналы</h2>
    ${signals.map((signal) => `<div class="cl-secondary-signal"><p class="cl-caption">${categories[signal.category] ?? ""}</p>${compareMetric(vacancy, signal.metric)}</div>`).join("")}
  </section>`;
}

function backLink(category) {
  return `<a class="cl-back-link" href="${escape(routeHash(category))}"><span aria-hidden="true">←</span> К вакансиям</a>`;
}

function disclosure(label, content, className = "", open = false) {
  return `<details class="cl-disclosure${className ? ` ${className}` : ""}"${open ? " open" : ""}><summary>${label}</summary><div class="cl-disclosure__content">${content}</div></details>`;
}

function impactMarkup(vacancy, historical) {
  const unit = escape(vacancy.impact_unit);
  const weekly = vacancy.projected_effect_7d;
  const approximate = Math.round(weekly);
  const one = { "откликов": "отклика", "показов": "показа", "переходов": "перехода", "просмотров": "просмотра" };
  const weeklyUnit = plural.select(approximate) === "one" ? (one[unit] ?? unit) : unit;
  const weeklyText = weekly > 0 && approximate === 0 ? "Меньше одного" : `Около ${count(approximate)} ${weeklyUnit}`;
  const entries = [
    [unit && Number.isFinite(vacancy.theoretical_gap), "Разница с ориентиром", `${count(vacancy.theoretical_gap)} ${unit}`,
      "Условный расчёт при достижении ориентира на том же объёме данных."],
    [!historical && unit && Number.isFinite(vacancy.projected_effect_7d), "Разница за 7 дней по тому же сценарию",
      weeklyText, `${vacancy.projection_basis ? `${vacancy.projection_basis} ` : ""}Расчёт до округления ${count(weekly)}.`],
    [!historical && unit && Number.isFinite(vacancy.action_effect), "Измеренный эффект действия",
      `${count(vacancy.action_effect)} ${unit}`, null],
  ].filter(([shown]) => shown);
  return entries.length ? `<section class="cl-conclusion__impact" aria-label="Сценарные оценки">
    ${entries.map(([, label, value, note]) => `<div><h3 class="cl-action-label">${label}</h3>
      ${value ? `<p class="cl-impact-value">${value}</p>` : ""}
      ${note ? `<p class="cl-caption">${escape(note)}</p>` : ""}</div>`).join("")}
  </section>` : "";
}

function checksMarkup(vacancy, historical) {
  const checks = historical ? [] : [
    ["Дополнительная проверка работодателя", vacancy.responsibility === "platform" && vacancy.next_action === vacancy.platform_action ? null : vacancy.employer_action],
    ["Что проверить площадке", vacancy.platform_action],
  ].filter(([, action]) => action && action !== vacancy.next_action);
  const followup = !historical ? vacancy.success_metric : null;
  const impact = impactMarkup(vacancy, historical);
  if (!checks.length && !followup && !impact) return "";
  return `<section class="cl-card cl-details-card" aria-label="Проверки и оценка">
    ${checks.map(([label, action]) => `<div><h3 class="cl-action-label">${label}</h3><p>${escape(action)}</p></div>`).join("")}
    ${followup ? `<div><h3 class="cl-action-label">Что измерить после изменения</h3><p>${escape(followup)}</p></div>` : ""}
    ${impact}
  </section>`;
}

function queueMarkup(vacancy) {
  const waiting = vacancy.candidates_needing_attention;
  if (vacancy.status !== "open" || !Number.isFinite(waiting) ||
      !["median_hours_to_first_action", "share_unprocessed_7d"].includes(vacancy.primary_metric)) return "";
  return `<section class="cl-card cl-queue-state" aria-labelledby="queue-state-label">
    <div><h2 id="queue-state-label">Текущая очередь</h2>
      <p>Кандидаты без решения в кабинете 7 дней и дольше</p></div>
    <strong class="cl-queue-state__value">${count(waiting)}</strong>
  </section>`;
}

function firstActionMetrics(vacancy) {
  if (!["median_hours_to_first_action", "share_unprocessed_7d"].includes(vacancy.primary_metric)) return "";
  const quality = vacancy.quality ?? {};
  const rows = [
    ["Отклики с первым действием в кабинете", quality.responses_observed, null],
    ["Отклики без первого действия", quality.applications_without_action, null],
    ["Из них ждут 7 дней и дольше", quality.mature_without_action, null],
    ["Доля откликов с первым действием", quality.first_action_coverage, "percent"],
  ].filter(([, value]) => Number.isFinite(value));
  if (!rows.length) return "";
  return `<section class="cl-card cl-details-card" aria-labelledby="first-action-label">
    <h2 class="cl-section-title" id="first-action-label">Учёт первого действия</h2>
    <dl class="cl-reliability">${descriptionItems(rows.map(([label, value, unit]) => [label, metricValue(value, unit)]))}</dl>
    <p class="cl-caption">Учтены действия, зарегистрированные в кабинете. Переписка и звонки вне кабинета могут отсутствовать.</p>
  </section>`;
}

function renderDetails(vacancy, category) {
  const historical = vacancy.status !== "open";
  const checks = checksMarkup(vacancy, historical);
  const response = firstActionMetrics(vacancy);
  const secondary = secondaryMarkup(vacancy);
  const severity = vacancy.diagnostic_status === "insufficient" ? statusLabels.insufficient : confidences[vacancy.severity] ?? "Проблем не выявлено";
  return `<div class="cl-details">
    <div class="cl-detail-intro">
      ${backLink(category)}
      <div class="cl-detail-heading"><h1 class="cl-h1 cl-view-title" tabindex="-1">${escape(vacancy.role)}</h1>${diagnostic(vacancy.diagnostic_status)}</div>
      <div class="cl-detail-intro__meta">${publicationLabel(vacancy)}<span class="cl-vacancy-context">${context(vacancy)}</span></div>
      <dl class="cl-detail-severity">${descriptionItems([["Критичность проблемы", severity]])}</dl>
    </div>
    <section class="cl-card cl-details-card cl-conclusion${hasSignal(vacancy) ? "" : " cl-conclusion--quiet"}" aria-labelledby="conclusion-label">
      <div class="cl-conclusion__body">
        <h2 class="cl-section-title" id="conclusion-label">${historical ? "Разбор результата" : "Краткий вывод"}</h2>
        ${briefMarkup(vacancy)}
        ${requirementSourceMarkup(vacancy)}
      </div>
      ${focusMetricsMarkup(vacancy)}
    </section>
    ${queueMarkup(vacancy)}
    <div class="cl-disclosures">
      ${disclosure("Метрики и воронка", `<div class="cl-detail-comparisons">${funnelMarkup(vacancy)}${evidenceMarkup(vacancy)}</div>`, "cl-metrics-funnel", true)}
      ${response ? disclosure("Как обрабатывались отклики", response) : ""}
      ${disclosure("Описание вакансии", descriptionMarkup(vacancy), "cl-description")}
      ${disclosure("Отзывы и гипотезы", `<section class="cl-card cl-details-card" id="feedback" aria-labelledby="feedback-label">${feedbackMarkup(vacancy)}</section>`)}
      ${disclosure("Профиль кандидатов", profileMarkup(vacancy))}
      ${disclosure("Надёжность вывода", reliabilityMarkup(vacancy))}
      ${checks ? disclosure(historical ? "Ретроспективная оценка" : "Дополнительные проверки и оценки", checks, "cl-checks") : ""}
      ${secondary ? disclosure("Дополнительные сигналы", secondary) : ""}
    </div>
  </div>`;
}

function findVacancy(id) {
  return dashboard?.vacancies.find(({ vacancy_id }) => vacancy_id === id);
}

function focusAfterNavigation(previous, route, findRow) {
  if (route.id === undefined && previous?.id !== undefined && findRow) {
    const rowLink = [...main.querySelectorAll("[data-vacancy]")].find((link) => link.dataset.vacancy === previous.id);
    const target = rowLink ?? main.querySelector(`[data-category="${route.category}"]`);
    if (target) {
      target.focus({ preventScroll: true });
      target.scrollIntoView({ block: "center" });
      return;
    }
  }
  main.querySelector("h1")?.focus({ preventScroll: true });
  window.scrollTo(0, 0);
}

function renderRoute({ moveFocus = false, findRow = true } = {}) {
  if (!dashboard) return;
  const previous = activeRoute;
  const route = getRoute();
  const history = main.querySelector(".cl-history");
  if (history) historyExpanded = history.open;
  if (route.id === undefined && previous?.id && findVacancy(previous.id)?.status !== "open") historyExpanded = true;
  activeRoute = route;
  const vacancy = findVacancy(route.id);
  document.title = `${vacancy ? vacancy.role : "Диагностика вакансий"} | Changellenge`;
  if (route.id === undefined) {
    main.innerHTML = renderOverview(route.category);
  } else if (vacancy) {
    main.innerHTML = renderDetails(vacancy, route.category);
  } else {
    main.innerHTML = `<h1 class="cl-h1 cl-view-title" tabindex="-1">Вакансия не найдена</h1>
      <div class="cl-card cl-state"><p>В текущем срезе нет вакансии по этой ссылке.</p>${backLink(route.category)}</div>`;
  }
  if (moveFocus) focusAfterNavigation(previous, route, findRow);
}

async function readJson(path) {
  const response = await fetch(path, { cache: "no-cache" });
  if (!response.ok) throw new Error(`HTTP ${response.status}`);
  return response.json();
}

async function loadDashboard() {
  main.setAttribute("aria-busy", "true");
  main.innerHTML = `<h1 class="cl-h1 cl-view-title">Диагностика вакансий</h1><p class="cl-card cl-state" role="status">Загружаем срез вакансий…</p>`;
  try {
    const snapshot = await readJson("public/dashboard.json");
    if (!Array.isArray(snapshot?.vacancies) || typeof snapshot.company !== "string" || typeof snapshot.as_of !== "string") {
      throw new Error("Неверный формат среза");
    }
    snapshot.vacancies.sort((a, b) => (b.priority_score ?? -1) - (a.priority_score ?? -1) || a.vacancy_id.localeCompare(b.vacancy_id));
    dashboard = { ...snapshot, vacancies: snapshot.vacancies.map(vacancyDisplayCopy) };
    sliceInfo.innerHTML = `<strong>${escape(dashboard.company)}</strong><small>Срез на ${dateMarkup(dashboard.as_of)}</small>`;
    sliceInfo.hidden = false;
    renderRoute();
  } catch {
    const help = location.protocol === "file:" ? "Откройте страницу через локальный HTTP-сервер, чтобы загрузить данные." : "Проверьте подключение и повторите загрузку.";
    main.innerHTML = `<h1 class="cl-h1 cl-view-title">Диагностика вакансий</h1>
      <div class="cl-card cl-state"><p role="alert"><strong>Не удалось загрузить срез вакансий.</strong><br>${help}</p>
        <button type="button" class="cl-btn" data-retry>Повторить загрузку</button></div>`;
  } finally {
    main.removeAttribute("aria-busy");
  }
}

async function loadInsights() {
  try {
    insights = await readJson("public/insights.json");
  } catch {
    return;
  }
  for (const action of main.querySelectorAll("[data-brief-action]")) {
    const vacancy = findVacancy(action.dataset.briefAction);
    if (vacancy) action.textContent = firstAction(vacancy);
  }
  const vacancy = findVacancy(activeRoute?.id);
  if (!vacancy) return;
  main.querySelector("#feedback").innerHTML = feedbackMarkup(vacancy);
  main.querySelector("[data-action-source]").innerHTML = actionSourceMarkup(vacancy);
  const original = main.querySelector(".cl-description__original");
  if (original) {
    original.innerHTML = originalDescriptionMarkup(vacancy);
    main.querySelector(".cl-description__notes").innerHTML = descriptionNotesMarkup(vacancy);
  }
}

async function copyDescription(button, original) {
  const feedback = main.querySelector(".cl-description__feedback");
  feedback.textContent = "";
  try {
    await navigator.clipboard.writeText(original);
    feedback.textContent = "Описание скопировано.";
  } catch {
    const selection = document.createElement("textarea");
    selection.className = "cl-copy-target";
    selection.value = original;
    selection.readOnly = true;
    document.body.append(selection);
    selection.select();
    let copied = false;
    try {
      copied = document.execCommand("copy");
    } catch {
      // The browser can disable clipboard commands.
    } finally {
      selection.remove();
      if (button.isConnected) button.focus({ preventScroll: true });
    }
    feedback.textContent = copied ? "Описание скопировано." : "Не удалось скопировать. Выделите текст описания и скопируйте его вручную.";
  }
}

window.addEventListener("hashchange", () => renderRoute({ moveFocus: true }));

document.querySelector(".cl-skip-link").addEventListener("click", (event) => {
  event.preventDefault();
  main.focus();
  main.scrollIntoView({ block: "start" });
});

main.addEventListener("click", (event) => {
  const button = event.target.closest("button");
  if (button?.hasAttribute("data-retry")) {
    loadDashboard();
    loadInsights();
    return;
  }
  if (button?.hasAttribute("data-copy-description")) {
    const vacancy = findVacancy(activeRoute?.id);
    if (typeof vacancy?.description === "string") copyDescription(button, vacancy.description);
    return;
  }
  if (button?.hasAttribute("data-show-description")) {
    const target = main.querySelector(".cl-description");
    target.open = true;
    const marked = [...target.querySelectorAll("mark")].find((element) => element.textContent === button.dataset.showDescription);
    const focus = marked ?? target.querySelector("summary");
    focus.focus({ preventScroll: true });
    focus.scrollIntoView({ block: "center" });
    return;
  }
  if (button?.hasAttribute("data-toggle-brief")) {
    const expanded = button.getAttribute("aria-expanded") === "true";
    const row = document.getElementById(button.getAttribute("aria-controls"));
    button.setAttribute("aria-expanded", String(!expanded));
    row.hidden = expanded;
    return;
  }
  const control = event.target.closest("[data-state], [data-chart-state], [data-category]");
  if (control) applyCompanyFilter(control);
});

main.addEventListener("keydown", (event) => {
  if (!event.target.matches("[data-chart-state]") || !["Enter", " "].includes(event.key)) return;
  event.preventDefault();
  if (!event.repeat) applyCompanyFilter(event.target);
});

function applyCompanyFilter(control) {
  const chosen = control.dataset.state || control.dataset.chartState || control.dataset.category;
  if (!Object.hasOwn(companyStates, chosen) && !Object.hasOwn(categories, chosen)) return;
  const category = chosen === activeRoute?.category ? "all" : chosen;
  history.replaceState(null, "", routeHash(category));
  renderRoute();
  const focusTarget = control.hasAttribute("data-chart-state")
    ? main.querySelector(`[data-chart-state="${chosen}"]`)
    : main.querySelector(`button[data-state="${chosen}"], .cl-issue-filter[data-category="${chosen}"]`);
  (focusTarget ?? main.querySelector("#company-title"))?.focus({ preventScroll: true });
}

loadDashboard();
loadInsights();
