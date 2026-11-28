"use strict";

const main = document.querySelector("#main-content");
const sliceInfo = document.querySelector("#slice-info");
const statusLabels = {
  problem: "Есть проблема",
  attention: "Требует внимания",
  normal: "В норме",
  insufficient: "Мало данных",
};
const categories = {
  all: "Все",
  visibility: "Видимость",
  attraction: "Привлекательность",
  profile: "Профиль кандидатов",
  process: "Процесс найма",
};
const publication = { open: "Открыта", closed: "Закрыта наймом", withdrawn: "Снята" };
const formats = { office: "Офис", hybrid: "Гибрид", remote: "Удалённо" };
const grades = { intern: "Intern", junior: "Junior", middle: "Middle", senior: "Senior" };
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
  opportunities_per_day: ["Подходящие выдачи и рекомендации за день", "opportunities", "активных дней с данными", "impressions"],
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
  screening_quality_gap: ["Разница долей приглашений по оценке оформления резюме", "points", "резюме с оценкой оформления до 3", "invites"],
};
const supportingMetrics = {
  visibility: ["opportunities_per_day", "delivery_rate", "serving_error_rate", "linked_ctr"],
  attraction: ["linked_ctr", "view_to_apply", "salary_midpoint"],
  profile: ["share_salary_above_range", "view_to_apply"],
  process: ["share_unprocessed_7d", "median_hours_to_first_action", "apply_to_invite", "offer_accept"],
};
const profileMetrics = [
  ["share_relevant", "Соответствуют требованиям"],
  ["share_overqualified", "Опыт или уровень выше требований"],
  ["share_underqualified", "Опыт или уровень ниже требований"],
  ["share_other_role", "Другая профессия"],
];
const notAvailable = "Нет данных";
const number = new Intl.NumberFormat("ru-RU", { maximumFractionDigits: 1 });
const signed = new Intl.NumberFormat("ru-RU", { maximumFractionDigits: 1, signDisplay: "exceptZero" });
const percent = new Intl.NumberFormat("ru-RU", { style: "percent", maximumFractionDigits: 1 });
const plural = new Intl.PluralRules("ru-RU");
const date = new Intl.DateTimeFormat("ru-RU", { day: "numeric", month: "long", year: "numeric", timeZone: "UTC" });

let dashboard;
let insights;
let activeRoute;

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
  const category = Object.hasOwn(categories, selected) ? selected : "all";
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
  const flagged = vacancies.filter(({ diagnostic_status }) => diagnostic_status === "problem" || diagnostic_status === "attention");
  return flagged.find(({ status }) => status === "open") ?? flagged[0];
}

function hasSignal(vacancy) {
  return ["problem", "attention"].includes(vacancy.diagnostic_status);
}

function briefMarkup(vacancy) {
  const metric = vacancy.primary_metric;
  const definition = metricInfo[metric];
  const actual = vacancy.actual_metrics?.[metric];
  const peer = vacancy.benchmark_metrics?.[metric];
  const facts = definition && Number.isFinite(actual)
    ? `${definition[0]} составляет ${metricValue(actual, definition[1])}${Number.isFinite(peer) ? ` при ориентире ${metricValue(peer, definition[1])}` : ""}.`
    : vacancy.evidence?.[0];
  const notes = [
    ["Что известно", vacancy.cause_with_evidence || facts],
    ["Причина", hasSignal(vacancy) && vacancy.responsibility === "unknown" ? "Пока неизвестна." : null],
    ["Что можете сделать вы", vacancy.employer_action],
    ["Что проверить платформе", vacancy.responsibility !== "employer" ? vacancy.platform_action : null],
  ].filter(([, value]) => value);
  const problem = vacancy.short_problem || vacancy.headline;
  return `<div class="cl-brief">
    ${problem ? `<p class="cl-brief__problem">${escape(problem)}</p>` : ""}
    ${notes.length ? `<dl class="cl-brief__notes">${descriptionItems(notes.map(([label, value]) => [label, escape(value)]))}</dl>` : ""}
  </div>`;
}

function renderSpotlight(vacancies, category) {
  const vacancy = selectSpotlight(vacancies);
  if (!vacancy) {
    let headline = "По измеренным этапам всё в норме";
    let detail = "В карточке вакансии есть воронка и сравнение с похожими вакансиями.";
    if (!vacancies.length) {
      headline = "В портфеле пока нет вакансий";
      detail = "Диагностика появится после первых показов, просмотров и откликов.";
    } else if (vacancies.every(({ diagnostic_status }) => diagnostic_status === "insufficient")) {
      headline = "Пока мало данных для вывода";
      detail = "Для диагностики нужны показы, просмотры, отклики и статусы кандидатов.";
    } else if (vacancies.some(({ diagnostic_status }) => diagnostic_status === "insufficient")) {
      detail = "Для части вакансий ещё нужны данные о трафике или статусах кандидатов.";
    }
    return `<section class="cl-priority cl-priority--quiet" aria-labelledby="priority-label"><div class="cl-priority__intro">
      <h2 class="cl-priority__label" id="priority-label">С какой вакансии начать?</h2>
      <h3 class="cl-priority__role">${headline}</h3><p>${detail}</p>
    </div></section>`;
  }
  const historic = vacancy.status !== "open";
  return `<section class="cl-priority" aria-labelledby="priority-label">
    <div class="cl-priority__intro">
      <h2 class="cl-priority__label" id="priority-label">С какой вакансии начать?</h2>
      <h3 class="cl-priority__role">${escape(vacancy.role)}</h3>
      <p class="cl-vacancy-context">${context(vacancy)}</p>
      <div class="cl-detail-intro__meta">${diagnostic(vacancy.diagnostic_status)}${historic ? publicationLabel(vacancy) : ""}</div>
      ${historic ? '<p class="cl-vacancy-context">Разбор результата</p>' : ""}
    </div>
    <div class="cl-priority__action">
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
    <td role="cell"><span class="cl-table-label" aria-hidden="true">Публикация</span>${publicationLabel(vacancy)}</td>
    <td role="cell"><span class="cl-table-label" aria-hidden="true">Проблемный этап</span><span class="cl-table-stage">${escape(vacancy.affected_stage || "—")}</span></td>
    <td role="cell"><div class="cl-row-score"><span class="cl-table-label" aria-hidden="true">Приоритет</span><span class="cl-score"><strong>${count(vacancy.priority_score)}</strong>${Number.isFinite(vacancy.priority_score) ? " <small>/ 100</small>" : ""}</span></div>
      <button type="button" class="cl-row-brief-toggle" aria-expanded="false" aria-controls="${escape(briefId)}" data-toggle-brief aria-label="Краткий вывод о вакансии ${escape(vacancy.role)} (${context(vacancy)})">Краткий вывод</button>
    </td>
    </tr><tr class="cl-vacancy-table__brief" role="row" id="${escape(briefId)}" hidden>
      <td role="cell" colspan="5">${briefMarkup(vacancy)}</td>
    </tr></tbody>`;
}

function vacancyTable(vacancies, category) {
  if (!vacancies.length) {
    return `<div class="cl-card cl-state">
      <p>${category === "all" ? "В портфеле пока нет вакансий" : "В этой категории пока нет вакансий"}</p>
      ${category !== "all" ? '<button class="cl-btn cl-btn--secondary" type="button" data-category="all">Показать все вакансии</button>' : ""}
    </div>`;
  }
  return `<div class="cl-table-wrap cl-vacancy-table-wrap">
    <table class="cl-table cl-vacancy-table" role="table" aria-labelledby="vacancies-label">
      <thead role="rowgroup"><tr role="row">
        <th role="columnheader" scope="col">Вакансия</th><th role="columnheader" scope="col">Диагностика</th>
        <th role="columnheader" scope="col">Публикация</th><th role="columnheader" scope="col">Проблемный этап</th>
        <th role="columnheader" scope="col" aria-sort="descending">Приоритет</th>
      </tr></thead>
      ${vacancies.map((vacancy) => vacancyRow(vacancy, category)).join("")}
    </table>
  </div>`;
}

function summaryItem(label, value, status, sublabel) {
  return `<li class="cl-kpi${status ? ` cl-status--${status}` : ""}">
    <span class="cl-kpi__label">${status ? '<span class="cl-status-marker" aria-hidden="true"></span>' : ""}${label}</span>
    <strong class="cl-kpi__value">${count(value)}</strong>
    ${sublabel ? `<small class="cl-kpi__sublabel">${sublabel}</small>` : ""}
  </li>`;
}

function renderOverview(category) {
  const vacancies = dashboard.vacancies;
  const found = category === "all" ? vacancies : vacancies.filter(({ problem_category }) => problem_category === category);
  return `<div class="cl-overview">
    <div class="cl-overview-intro">
      <h1 class="cl-h1 cl-view-title" tabindex="-1">Диагностика вакансий</h1>
      <ul class="cl-portfolio-summary" aria-label="Сводка портфеля">
        ${summaryItem("Всего вакансий", vacancies.length, null, `В работе ${count(vacancies.filter(({ status }) => status === "open").length)}`)}
        ${Object.entries(statusLabels).map(([code, label]) => summaryItem(label, vacancies.filter(({ diagnostic_status }) => diagnostic_status === code).length, code)).join("")}
      </ul>
    </div>
    ${renderSpotlight(vacancies, category)}
    <section class="cl-vacancies" aria-labelledby="vacancies-label">
      <div class="cl-vacancies__heading"><h2 class="cl-section-title" id="vacancies-label">Все вакансии</h2>
        <p class="cl-caption" id="result-count" role="status">Найдено ${count(found.length)} из ${count(vacancies.length)}</p>
      </div>
      <div class="cl-filters" role="group" aria-label="Категория диагностики">
        ${Object.entries(categories).map(([code, label]) => `<button class="cl-filter" type="button" data-category="${code}" aria-pressed="${code === category}" aria-controls="vacancy-results">${label}</button>`).join("")}
      </div>
      <div id="vacancy-results">${vacancyTable(found, category)}</div>
    </section>
  </div>`;
}

function compareMetric(vacancy, key) {
  const [label, unit, baseLabel] = metricInfo[key];
  const actual = vacancy.actual_metrics?.[key];
  const peer = vacancy.benchmark_metrics?.[key];
  const details = vacancy.metric_details?.[key] ?? {};
  const sample = details.benchmark_sample_size;
  const companies = details.benchmark_company_count;
  const segment = details.benchmark_segment;
  const limited = details.benchmark_reliability === "limited";
  const showDelta = ["percent", "points"].includes(unit) && Number.isFinite(actual) && Number.isFinite(peer);
  const base = key === "median_hours_to_first_action" ? `${count(details.denominator)} из ${count(vacancy.funnel?.applies)} откликов с первым действием` : `${count(details.denominator)} ${baseLabel}`;
  const denominator = Number.isFinite(details.denominator) ? `<small>${base}</small>` : "";
  return `<article class="cl-metric-card">
    <h3>${label}</h3>
    <dl class="cl-metric-compare">
      <div><dt>Факт</dt><dd>${metricValue(actual, unit)}</dd>${denominator}</div>
      <div><dt>Ориентир по похожим вакансиям</dt><dd>${metricValue(peer, unit)}</dd>
        ${Number.isFinite(sample) && Number.isFinite(companies) ? `<small>Вакансий ${count(sample)}, работодателей ${count(companies)}</small>` : ""}
      </div>
    </dl>
    ${showDelta ? `<p class="cl-metric-delta">Разница с ориентиром <strong>${signed.format((actual - peer) * 100)} п. п.</strong></p>` : ""}
    ${segment ? `<p class="cl-comparison-note">Сравнение по группе «${escape(segment.replaceAll(" · ", ", "))}».</p>` : ""}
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

function funnelRow([key, label, transition], vacancy, max) {
  const value = vacancy.funnel?.[key];
  const rate = vacancy.actual_metrics?.[transition];
  const affected = metricInfo[vacancy.primary_metric]?.[3] === key;
  const bar = max && Number.isFinite(value) ? Math.max(0, Math.min(100, 100 * value / max)) : 0;
  return `<div class="cl-funnel-row${affected ? " cl-funnel-row--affected" : ""}" data-stage="${key}">
    <span class="cl-funnel-row__stage">${label}${affected ? '<small>Проблемный этап</small>' : ""}</span>
    <span class="cl-progress cl-progress--muted" aria-hidden="true"><span class="cl-progress__bar" style="width:${bar}%"></span></span>
    <span class="cl-funnel-row__count"><span class="cl-visually-hidden">Количество </span>${count(value)}</span>
    <span class="cl-funnel-row__rate">${transition ? `<span class="cl-visually-hidden">${metricInfo[transition][0]} </span>${metricValue(rate, "percent")}` : "—"}</span>
  </div>`;
}

function descriptionItems(items) {
  return items.map(([label, value]) => `<div><dt>${label}</dt><dd>${value}</dd></div>`).join("");
}

function funnelMarkup(vacancy) {
  const funnel = vacancy.funnel ?? {};
  const max = Math.max(0, ...stages.map(([key]) => funnel[key]).filter(Number.isFinite));
  const trafficBreakdown = [
    ["Связанные с показом просмотры", funnel.linked_views],
    ["Просмотры по прямым ссылкам", funnel.direct_views],
  ].filter(([, value]) => Number.isFinite(value));
  const times = ["median_hours_to_first_action", "invite_to_interview_days", "interview_to_offer_days", "offer_to_hire_days"]
    .filter((key) => Object.hasOwn(vacancy.actual_metrics ?? {}, key));
  const rejects = [
    ["rejected_screening", "Работодатель отказал на скрининге"], ["rejected_interview", "Работодатель отказал после интервью"],
    ["withdrawn", "Кандидат отозвал отклик"], ["offer_declined", "Кандидат отклонил оффер"],
  ].filter(([key]) => Object.hasOwn(funnel, key));
  const stage = vacancy.affected_stage;
  const partial = Number.isFinite(vacancy.data_coverage) && vacancy.data_coverage < 1;
  return `<section class="cl-card cl-details-card" aria-labelledby="funnel-label">
    <h2 class="cl-section-title" id="funnel-label">Воронка найма</h2>
    ${stage ? `<p class="cl-funnel-affected"><strong>Проблемный этап</strong> ${escape(stage)}</p>` : ""}
    <div class="cl-funnel-rows">
      <div class="cl-funnel-row cl-funnel-row--head" aria-hidden="true"><span>Этап</span><span></span><span>Количество</span><span>Переход</span></div>
      ${stages.map((stageInfo) => funnelRow(stageInfo, vacancy, max)).join("")}
    </div>
    ${trafficBreakdown.length ? `<dl class="cl-reliability cl-traffic-breakdown">${descriptionItems(trafficBreakdown.map(([label, value]) => [label, count(value)]))}</dl>` : ""}
    <p class="cl-comparison-note">Переход от показа к просмотру учитывает только просмотры из поиска и рекомендаций, связанные с показом. Просмотры по прямым ссылкам входят в общее число просмотров.</p>
    <p class="cl-comparison-note">Переходы после отклика рассчитаны по кандидатам с полным периодом наблюдения.</p>
    ${Number.isFinite(vacancy.quality?.post_invite_status_coverage) && vacancy.quality.post_invite_status_coverage < 0.7
      ? `<p class="cl-comparison-note">После приглашения известны статусы ${metricValue(vacancy.quality.post_invite_status_coverage, "percent")} откликов. В воронке видны зарегистрированные интервью, офферы и наймы.</p>` : ""}
    ${partial ? '<p class="cl-comparison-note">Переход к отклику рассчитан по дням с известным числом просмотров.</p>' : ""}
    ${times.length ? `<h3 class="cl-subtitle">Время переходов</h3><dl class="cl-reliability">${descriptionItems(times.map((key) => [metricInfo[key][0], metricValue(vacancy.actual_metrics[key], metricInfo[key][1])]))}</dl>` : ""}
    ${rejects.length ? `<h3 class="cl-subtitle">Отказы и отозванные отклики</h3><dl class="cl-reliability">${descriptionItems(rejects.map(([key, label]) => [label, count(funnel[key])]))}</dl>` : ""}
  </section>`;
}

function textList(items, className = "cl-evidence-list") {
  if (!Array.isArray(items) || !items.length) return "";
  return `<ul class="${className}">${items.map((item) => `<li>${escape(item)}</li>`).join("")}</ul>`;
}

function quoteSource(source) {
  if (typeof source === "string") return source;
  return source?.label ?? source?.id ?? "";
}

function sourcesFor(item) {
  return [item, ...(Array.isArray(item.related_sources) ? item.related_sources : [])]
    .filter(({ quote, source }) => typeof quote === "string" && quote && quoteSource(source));
}

function sourcedItems(items) {
  return Array.isArray(items) ? items.filter((item) => item && typeof item.text === "string" && sourcesFor(item).length) : [];
}

function renderQuote(item) {
  return `<article class="cl-quote">
    <h3>${escape(item.text)}</h3>
    ${sourcesFor(item).map(({ quote, source }) => `<figure><blockquote>«${escape(quote)}»</blockquote><figcaption>${escape(quoteSource(source))}</figcaption></figure>`).join("")}
  </article>`;
}

function feedbackMarkup(vacancy) {
  const cached = insights?.[vacancy.vacancy_id] ?? vacancy.ai_insights;
  const themes = sourcedItems(cached?.themes);
  const observations = sourcedItems(cached?.observations);
  const hypotheses = [...new Set([cached?.hypothesis, ...(vacancy.hypotheses ?? [])].filter(Boolean))];
  const summary = vacancy.feedback_summary ?? {};
  const counted = Number.isInteger(summary.review_count);
  const reach = Number.isFinite(summary.respondent_share)
    ? `Обратную связь оставили ${count(summary.respondent_count)} из ${count(summary.applicant_count)} откликнувшихся (${percent.format(summary.respondent_share)}).`
    : "Долю откликнувшихся, оставивших отзыв, определить нельзя.";
  const cited = new Set(themes.flatMap(sourcesFor).map(item => item.source));
  const excerpts = (summary.excerpts ?? []).filter(item => !cited.has(item.source));
  return `<h2 class="cl-section-title" id="feedback-label">Обратная связь кандидатов</h2>
    <p class="cl-feedback-count">${counted ? `Отзывов в срезе — ${count(summary.review_count)}. ` : ""}${escape(reach)}</p>
    <p class="cl-muted">${summary.review_count === 0 ? "По отзывам пока нельзя судить об опыте кандидатов." : "Отзывы добровольные. Опыт тех, кто решил ответить, может отличаться от опыта остальных кандидатов."}</p>
    ${themes.length ? `<div class="cl-quotes">${themes.map(renderQuote).join("")}</div>` : ""}
    ${excerpts.length ? `<details class="cl-disclosure"><summary>Прочитать выдержки из отзывов</summary><div class="cl-quotes">${excerpts.map(item => `<figure class="cl-quote"><blockquote>«${escape(item.text)}»</blockquote><figcaption>${dateMarkup(item.date)}</figcaption></figure>`).join("")}</div></details>` : ""}
    ${observations.length ? `<div class="cl-hypotheses"><h3>Сравнение описаний вакансий</h3><div class="cl-quotes">${observations.map(renderQuote).join("")}</div></div>` : ""}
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
    ["Смежная специализация", example.adjacent_specialization ? escape(example.adjacent_specialization) : ""],
    ["Опыт", experience],
    ["Ожидания до вычета налогов", Number.isFinite(example.expected_salary) ? metricValue(example.expected_salary, "salary") : ""],
    ["Статус отклика", escape(example.observed_status)],
  ].filter(([, value]) => value);
  const skills = textList(example.skills, "cl-applicant-skills");
  const differences = textList(example.differences);
  return `<li class="cl-applicant-example" data-application-ref="${escape(example.application_ref)}">
    <div class="cl-applicant-example__heading">
      <h4>${escape(role)}</h4>
      <p class="cl-caption">${[example.application_ref ? `Отклик ${escape(example.application_ref)}` : "", example.applied_at ? dateMarkup(example.applied_at) : ""].filter(Boolean).join(", ")}</p>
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
  const salaryRange = [vacancy.salary_from, vacancy.salary_to].every(Number.isFinite)
    ? `${count(vacancy.salary_from)}–${count(vacancy.salary_to)} ₽ / мес.` : "";
  return `<section class="cl-card cl-details-card" aria-labelledby="profile-label">
    <h2 class="cl-section-title" id="profile-label">Профиль кандидатов</h2>
    ${Number.isFinite(n) ? `<p class="cl-muted">Откликов в выборке <strong>${count(n)}</strong></p>` : ""}
    ${available.length ? `<dl class="cl-profile-grid">${descriptionItems(available.map(([key, label]) => [label, metricValue(profile[key], "percent")]))}</dl>` : ""}
    ${Number.isFinite(salary) ? `<dl><div class="cl-profile-salary"><dt>Зарплатные ожидания выше диапазона</dt><dd>${metricValue(salary, "percent")}</dd>${salaryRange ? `<small>Диапазон вакансии ${salaryRange}</small>` : ""}</div></dl>` : ""}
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
    ${vacancy.responsibility === "employer" && vacancy.platform_action ? `<h3 class="cl-subtitle">Что может проверить площадка</h3><p>${escape(vacancy.platform_action)}</p>` : ""}
    ${missing ? `<h3 class="cl-subtitle">Каких данных не хватает</h3>${missing}` : ""}
    ${textList(vacancy.limitations, "cl-limitations-list")}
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

function disclosure(label, content) {
  return `<details class="cl-disclosure"><summary>${label}</summary><div class="cl-disclosure__content">${content}</div></details>`;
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
      weeklyText, `${vacancy.projection_basis} Расчёт до округления: ${count(weekly)}.`],
    [!historical && Number.isFinite(vacancy.candidates_needing_attention), "Кандидаты без решения в кабинете 7 дней и дольше",
      count(vacancy.candidates_needing_attention), null],
    [!historical && unit && Number.isFinite(vacancy.action_effect), "Измеренный эффект действия",
      `${count(vacancy.action_effect)} ${unit}`, null],
  ].filter(([shown]) => shown);
  return entries.length ? `<aside class="cl-conclusion__impact" aria-label="Оценки и объём работы">
    ${entries.map(([, label, value, note]) => `<div><h3 class="cl-action-label">${label}</h3>
      ${value ? `<p class="cl-impact-value">${value}</p>` : ""}
      ${note ? `<p class="cl-caption">${escape(note)}</p>` : ""}</div>`).join("")}
  </aside>` : "";
}

function renderDetails(vacancy, category) {
  const historical = vacancy.status !== "open";
  const impact = impactMarkup(vacancy, historical);
  const secondary = secondaryMarkup(vacancy);
  return `<div class="cl-details">
    <div class="cl-detail-intro">
      ${backLink(category)}
      <div class="cl-detail-heading"><h1 class="cl-h1 cl-view-title" tabindex="-1">${escape(vacancy.role)}</h1>${diagnostic(vacancy.diagnostic_status)}</div>
      <div class="cl-detail-intro__meta">${publicationLabel(vacancy)}<span class="cl-vacancy-context">${context(vacancy)}</span></div>
      <p class="cl-caption">Дата расчёта ${dateMarkup(vacancy.calculated_at ?? dashboard.as_of)}</p>
    </div>
    <section class="cl-card cl-details-card cl-conclusion${hasSignal(vacancy) ? "" : " cl-conclusion--quiet"}${impact ? "" : " cl-conclusion--wide"}" aria-labelledby="conclusion-label">
      <div class="cl-conclusion__body">
        <h2 class="cl-section-title" id="conclusion-label">${historical ? "Разбор результата" : "Краткий вывод"}</h2>
        ${briefMarkup(vacancy)}
        ${!historical && vacancy.success_metric && (vacancy.employer_action || vacancy.platform_action) ? `<div><h3 class="cl-action-label">Что измерить после изменения</h3><p>${escape(vacancy.success_metric)}</p></div>` : ""}
      </div>
      ${impact}
    </section>
    <div class="cl-disclosures">
      ${disclosure("Метрики и воронка", `<div class="cl-detail-comparisons">${evidenceMarkup(vacancy)}${funnelMarkup(vacancy)}</div>`)}
      ${disclosure("Отзывы и гипотезы", `<section class="cl-card cl-details-card" id="feedback" aria-labelledby="feedback-label">${feedbackMarkup(vacancy)}</section>`)}
      ${disclosure("Профиль кандидатов", profileMarkup(vacancy))}
      ${disclosure("Надёжность вывода", reliabilityMarkup(vacancy))}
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
    snapshot.vacancies.sort((a, b) => b.priority_score - a.priority_score || Number(b.status === "open") - Number(a.status === "open") || a.vacancy_id.localeCompare(b.vacancy_id));
    dashboard = snapshot;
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
  const feedback = main.querySelector("#feedback");
  const vacancy = findVacancy(activeRoute?.id);
  if (feedback && vacancy) feedback.innerHTML = feedbackMarkup(vacancy);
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
  if (button?.hasAttribute("data-toggle-brief")) {
    const expanded = button.getAttribute("aria-expanded") === "true";
    const row = document.getElementById(button.getAttribute("aria-controls"));
    button.setAttribute("aria-expanded", String(!expanded));
    row.hidden = expanded;
    return;
  }
  const category = button?.dataset.category;
  if (!Object.hasOwn(categories, category) || category === activeRoute?.category) return;
  history.replaceState(null, "", routeHash(category));
  renderRoute();
  main.querySelector(`.cl-filter[data-category="${category}"]`)?.focus({ preventScroll: true });
});

loadDashboard();
loadInsights();
