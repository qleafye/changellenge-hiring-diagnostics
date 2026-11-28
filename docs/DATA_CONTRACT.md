# Контракт данных демонстрационного кабинета

CSV в UTF-8. Идентификаторы — непрозрачные строки. Даты ISO, время местное, суммы в рублях за месяц, доли от 0 до 1. Пустая ячейка или JSON null означает отсутствие наблюдения. Ноль означает измеренное отсутствие событий.

Сохраняем заголовки исходного generate.py, кроме удаления скрытого true_fit_score. companies.company_id → vacancies.company_id. applications связывает vacancies и candidates по внешним ключам. application_events(application_id,event_type,event_at) содержит историю. vacancy_daily(vacancy_id,date,views,impressions) содержит экспозицию. funnel_daily и vacancy_applicant_profile вычисляются по наблюдаемым источникам. candidate_feedback хранит vacancy_id,date,stage,rating,text,candidate_id. ground_truth доступен только оценщику. market_benchmarks описывает сравнения. Точные поля CSV фиксирует генератор.

Публичный интерфейс — UTF-8 JSON public/dashboard.json, объект {as_of,company,vacancies}. company — название, as_of — ISO дата. Каждый элемент vacancies содержит vacancy_id, role, grade, city, remote, status, age_days, diagnostic_status (problem/attention/normal/insufficient), problem_category (visibility/attraction/profile/process или null), affected_stage, severity, priority_score (0–100 или null, если оценки нет), evidence (массив строк), actual_metrics, benchmark_metrics, benchmark_sample_size, benchmark_company_count, benchmark_segment, hypotheses (массив строк), recommendation, theoretical_gap (число или null), impact_unit, confidence_level, data_coverage (доля), limitations (массив строк), success_metric, ai_insights (nullable), calculated_at. funnel — объект с показами impressions, просмотрами views и этапами applies, invites, interviews, offers, hires. headline — вывод на русском. Отдельный public/insights.json связывает vacancy_id со смысловым анализом по цитатам. Браузеру доступны только публичные агрегаты и отобранные фрагменты текстов.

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
| candidate_feedback | vacancy_id (FK), date (дата), stage (этап), rating (1–5), text, candidate_id (FK). Пара vacancy_id/candidate_id определяет автора в рамках вакансии. Номер записи в зафиксированном CSV служит ссылкой для AI-пакета |
| market_benchmarks | role, grade, city, median_salary, p25, p75 (руб./мес.), median_view_to_apply, median_apply_to_invite, median_offer_accept (доли), median_days_to_close, vacancies, companies, view_to_apply_sample_size, apply_to_invite_sample_size, offer_accept_sample_size, days_to_close_sample_size (целые базы соответствующих показателей) |
| ground_truth | vacancy_id, injected_problems (список факторов), realized_signals (JSON со значениями наблюдений и параметром сравнения для оценщика) |

Для вакансии status принимает open, closed (план найма выполнен) или withdrawn (снята). В открытой многоместной вакансии могут быть наймы. Грейды вакансий junior, middle, senior. remote принимает office, hybrid, remote. Логические значения CSV — true/false. Последний статус отклика и событие различаются: например, статус interview соответствует событию interviewed. Наблюдаемые события: applied, viewed_by_hr, rejected_screening, invited, interviewed, rejected_interview, offered, offer_declined, hired, withdrawn. Пропуски статуса и пропуски просмотров сохраняются при расчёте покрытия.

В публичном результате short_problem, cause_with_evidence и next_action — короткие строки первого уровня. metric_details описывает базу и сегмент для каждого сравнения. profile и quality содержат агрегированные доли и численность наблюдений. При отсутствии оценки UI показывает причину или пропуск. Снимок готовится для as_of, все значения пересчитываются вместе. Для иной даты нужны наблюдения о статусах на соответствующую дату.

В версии Product Excellence funnel.views принимает null, когда нет ни одного дня с измеренными просмотрами. При наблюдении нуля просмотров значение остаётся числом 0.

## Видимость, ответственные стороны и примеры

В `vacancy_traffic_daily` ключ составляют vacancy_id, date, source (search, recommendation, direct). eligible_opportunities — число возможностей показа, impressions — состоявшиеся показы, linked_views — открытия после показа, direct_views — прямые переходы, serving_errors — ошибки доставки. Поля с неприменимым источником или без измерения пусты. В `market_demand_daily` ключ role, grade, city, date, source определяет число сессий сегмента до подбора вакансий. В vacancies.salary_shown_in_card зафиксировано, видна ли вилка в превью. Это поле не описывает настройки, доступные работодателю.

В vacancy_daily и funnel_daily поле impressions хранит число показов. Для CTR складываются только пары linked_views и impressions с наблюдаемыми значениями. Прямые переходы входят в views и исключаются из CTR. Нулевой или неизвестный знаменатель даёт null.

| Поле публичной карточки | Смысл |
|---|---|
| responsibility | employer, platform, shared, external, unknown. Зона обоснованной проверки или внешнего ограничения. Причинная вина не измерена. |
| responsibility_evidence, additional_data_required | Массивы наблюдаемых оснований и недостающих данных. |
| employer_action, platform_action | Конкретные действия каждой стороны, строка или null. |
| theoretical_gap, impact_unit | Историческая разница с ориентиром на сопоставимой базе и её единица. |
| projected_effect_7d, projection_basis, action_effect | Недельный сценарий для открытой вакансии и его база. Эффект самого действия пока неизвестен. |
| candidates_needing_attention | Число разных кандидатов с наблюдаемым нерешённым откликом старше недели. |
| feedback_summary | review_count, applicant_count, respondent_count, respondent_share и до трёх excerpts с датой и источником. Знаменатель — уникальные откликнувшиеся. При отсутствии связи со всеми авторами доля null. |
| applicant_examples | До пяти реальных связей в синтетических данных. Отклик, наблюдаемый статус, роль, уровень, стаж, навыки, ожидания, текст и различия с объявлением. Пустой список при отсутствии откликов. |

Примеры выбираются по разнообразию наблюдаемых профессиональных профилей и ожиданий, показываются по времени отклика. Идентификаторы кандидатов остаются в исходных CSV. Публичные примеры не участвуют в расчёте диагноза и в пакете LLM.

## Текст объявления и проверка цитаты

Публичная карточка содержит `description`, точную строку `vacancies.description` по тому же `vacancy_id`. Заголовок собирается из роли и грейда. Вилка и формат берутся из отдельных полей вакансии. Единственная копируемая строка — оригинал описания. Обязанности, требования и условия остаются в том виде, в котором их написал синтетический автор.

В подписанной сборке `ai_input_hash` связывает числовую карточку с одной версией AI-пакета. Подсветка требует `observations[].highlight`, ссылки на это же объявление и дословного вхождения цитаты. Поле `employer_action_refinement` с `text`, `source` и `quote` описывает применимое уточнение совета. Пустой или устаревший разбор оставляет доступным оригинал объявления.

Для завершённых вакансий поля действий сторон пусты. `next_action` даёт ретроспективное пояснение. У открытой вакансии `quality.responses_observed` и `first_action_coverage` описывают базу наблюдаемой медианы. `applications_without_action` включает все отклики без первого действия в кабинете, `mature_without_action` выделяет из них отклики возрастом от семи суток. `observed_waiting_candidates` считает разных кандидатов с нерешённым откликом и допускает уже просмотренный отклик. Эти группы пересекаются.

У каждого показателя `metric_details` указывает свою базу сравнения. `benchmark_expanded_dimensions` перечисляет снятые ограничения сегмента. Для просрочки `benchmark_zero_count` показывает число сопоставимых вакансий с наблюдаемым нулём.

`problem_categories` перечисляет все выявленные категории вакансии без повторов. Компания считает только открытые вакансии с состоянием «Есть проблема» или «Требует внимания». Группа «Завершены» объединяет оба типа завершения и исключается из этих категорий. `funnel_transitions` хранит отдельные пары наблюдаемых числителей и знаменателей. В `metric_details` у зрелых когорт указан срок ожидания, у каждой метрики — определение и период. `quality.explicit_experience` при явном требовании к минимальному опыту отдельно показывает число анкет с указанным общим стажем и число достигших порога, по всем анкетам и по совпадающим профессии и уровню. Коммерческий характер стажа из этой цифры установить нельзя.
