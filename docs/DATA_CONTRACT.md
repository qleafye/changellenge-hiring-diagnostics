# Контракт среза v1

CSV в UTF-8. Идентификаторы — непрозрачные строки. Даты ISO, время местное, суммы в рублях за месяц, доли от 0 до 1. Пустая ячейка или JSON null означает отсутствие наблюдения. Ноль означает измеренное отсутствие событий.

Сохраняем заголовки исходного generate.py, кроме удаления скрытого true_fit_score. companies.company_id → vacancies.company_id. applications связывает vacancies и candidates по внешним ключам. application_events(application_id,event_type,event_at) содержит историю. vacancy_daily(vacancy_id,date,views) содержит экспозицию. funnel_daily и vacancy_applicant_profile вычисляются по наблюдаемым источникам. candidate_feedback хранит vacancy_id,date,stage,rating,text. ground_truth доступен только оценщику. market_benchmarks описывает сравнения. Точные поля CSV фиксирует генератор.

Публичный интерфейс — UTF-8 JSON public/dashboard.json, объект {as_of,company,vacancies}. company — название, as_of — ISO дата. Каждый элемент vacancies содержит vacancy_id, role, grade, city, remote, status, age_days, diagnostic_status (problem/attention/normal/insufficient), problem_category (visibility/attraction/profile/process или null), affected_stage, severity, priority_score (0–100), evidence (массив строк), actual_metrics, benchmark_metrics, benchmark_sample_size, benchmark_company_count, benchmark_segment, hypotheses (массив строк), recommendation, potential_impact (число или null), impact_unit, confidence_level, data_coverage (доля), limitations (массив строк), success_metric, ai_insights (nullable), calculated_at. funnel — объект с числовыми views, applies, invites, interviews, offers, hires. headline — вывод на русском. Отдельный public/insights.json связывает vacancy_id со смысловым анализом по цитатам. Браузеру доступны только публичные агрегаты и отобранные фрагменты текстов.

## Словарь таблиц

| Таблица | Поля и типы |
|---|---|
| companies | company_id (PK), name, industry, size (категория численности), rating (вещественное, 1–5) |
| vacancies | vacancy_id (PK), company_id (FK), role, grade, city, remote, salary_from и salary_to (целые руб./мес.), published_at, closed_at (даты), status, description, has_salary_in_text, mentions_remote, mentions_stack, mentions_growth (логические), description_len (слова), recruiter_avg_response_hours (часы), positions (количество мест) |
| candidates | candidate_id (PK), role, grade, experience_years, city, remote_pref, expected_salary (руб./мес.), skills (разделитель ;), resume_quality (качество оформления), adjacent_specialization, resume_summary (текст) |
| applications | application_id (PK), vacancy_id и candidate_id (FK), applied_at, first_hr_action_at, status_updated_at (дата-время), status, status_is_known (логическое), withdrawn_reason |
| application_events | application_id (FK), event_type, event_at (дата-время). В срезе один переход каждого вида на отклик |
| vacancy_daily | (vacancy_id, date), views (целое, пустая ячейка при пропуске) |
| funnel_daily | (vacancy_id, date), views, applies, invites, interviews, offers, hires, rejects_by_company, rejects_by_candidate (дневные количества) |
| vacancy_applicant_profile | vacancy_id (PK/FK), n_applies (целое), share_relevant, share_overqualified, share_underqualified, share_salary_above_range, share_unprocessed_7d, share_status_known (доли), median_hours_to_first_action (часы) |
| candidate_feedback | vacancy_id (FK), date (дата), stage (этап), rating (1–5), text. Номер записи в зафиксированном CSV служит ссылкой для AI-пакета |
| market_benchmarks | role, grade, city, median_salary, p25, p75 (руб./мес.), median_view_to_apply, median_apply_to_invite, median_offer_accept (доли), median_days_to_close, vacancies, companies, view_to_apply_sample_size, apply_to_invite_sample_size, offer_accept_sample_size, days_to_close_sample_size (целые базы соответствующих показателей) |
| ground_truth | vacancy_id, injected_problems (список факторов), realized_signals (JSON со значениями наблюдений и параметром сравнения для оценщика) |

Для вакансии status принимает open, closed (план найма выполнен) или withdrawn (снята). В открытой многоместной вакансии могут быть наймы. Грейды вакансий junior, middle, senior. remote принимает office, hybrid, remote. Логические значения CSV — true/false. Последний статус отклика и событие различаются: например, статус interview соответствует событию interviewed. Наблюдаемые события: applied, viewed_by_hr, rejected_screening, invited, interviewed, rejected_interview, offered, offer_declined, hired, withdrawn. Пропуски статуса и пропуски просмотров сохраняются при расчёте покрытия.

В публичном результате short_problem, cause_with_evidence и next_action — короткие строки первого уровня. metric_details описывает базу и сегмент для каждого сравнения. profile и quality содержат агрегированные доли и численность наблюдений. При отсутствии оценки UI показывает причину или пропуск. Снимок готовится для as_of, все значения пересчитываются вместе. Для иной даты нужны наблюдения о статусах на соответствующую дату.

В версии Product Excellence funnel.views принимает null, когда нет ни одного дня с измеренными просмотрами. При наблюдении нуля просмотров значение остаётся числом 0.
