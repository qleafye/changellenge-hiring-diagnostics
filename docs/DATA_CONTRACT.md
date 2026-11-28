# Контракт данных демонстрационного кабинета

CSV и JSON используют UTF-8. Идентификаторы хранятся как непрозрачные строки. Даты и время соответствуют ISO 8601, время местное. Суммы указаны в рублях за месяц, доли лежат в диапазоне от 0 до 1. Пустая ячейка или `null` означают отсутствие измерения. Ноль означает наблюдаемое отсутствие событий.

## Словарь таблиц

Генератор задаёт точные заголовки CSV. Связи, объёмы и правила для синтетической выгрузки перечислены в справочнике. [Справочник CSV](../data/README.md)

| Таблица | Поля и типы |
|---|---|
| `companies` | `company_id` (PK), `name`, `industry`, `size` (категория численности), `rating` (вещественное, от 1 до 5) |
| `vacancies` | `vacancy_id` (PK), `company_id` (FK), `role`, `grade`, `city`, `remote`, `salary_from` и `salary_to` (целые, руб./мес.), `published_at` и `closed_at` (даты), `status`, `description`, `has_salary_in_text`, `mentions_remote`, `mentions_stack`, `mentions_growth` и `salary_shown_in_card` (логические), `description_len` (число слов), `recruiter_avg_response_hours` (часы), `positions` (число мест) |
| `candidates` | `candidate_id` (PK), `role`, `grade`, `experience_years`, `city`, `remote_pref`, `expected_salary` (руб./мес.), `skills` (разделитель `;`), `resume_quality` (качество оформления), `adjacent_specialization`, `resume_summary` (текст) |
| `applications` | `application_id` (PK), `vacancy_id` и `candidate_id` (FK), `applied_at`, `first_hr_action_at` и `status_updated_at` (дата и время), `status`, `status_is_known` (логическое), `withdrawn_reason` |
| `application_events` | `application_id` (FK), `event_type`, `event_at` (дата и время). Один переход каждого вида на отклик в пределах среза |
| `vacancy_daily` | Ключ `vacancy_id, date`. Число просмотров `views` и показов `impressions` (целые или пропуск) |
| `vacancy_traffic_daily` | Ключ `vacancy_id, date, source`. Целые счётчики `eligible_opportunities`, `impressions`, `linked_views`, `direct_views`, `serving_errors`. Пропуск при отсутствии измерения или неприменимом источнике |
| `market_demand_daily` | Ключ `role, grade, city, date, source`. `sessions` (число сессий сегмента до подбора вакансий) |
| `funnel_daily` | Ключ `vacancy_id, date`. Дневные количества `views`, `applies`, `invites`, `interviews`, `offers`, `hires`, `rejects_by_company`, `rejects_by_candidate`, `impressions` |
| `vacancy_applicant_profile` | `vacancy_id` (PK/FK), `n_applies` (целое), `share_relevant`, `share_overqualified`, `share_underqualified`, `share_salary_above_range`, `share_unprocessed_7d`, `share_status_known` (доли), `median_hours_to_first_action` (часы) |
| `candidate_feedback` | `vacancy_id` (FK), `date` (дата), `stage` (этап), `rating` (от 1 до 5), `text`, `candidate_id` (FK). Уникальная пара `vacancy_id, candidate_id`. Номер записи служит ссылкой для AI-пакета |
| `market_benchmarks` | `role`, `grade`, `city`, `median_salary`, `p25`, `p75` (руб./мес.), `median_view_to_apply`, `median_apply_to_invite`, `median_offer_accept` (доли), `median_days_to_close` (дни), `vacancies`, `companies`, `view_to_apply_sample_size`, `apply_to_invite_sample_size`, `offer_accept_sample_size`, `days_to_close_sample_size` (целые количества) |
| `ground_truth` | `vacancy_id`, `injected_problems` (список факторов), `realized_signals` (JSON наблюдений и базы сравнения). Таблицу читает оценщик |

Статусы вакансии — `open`, `closed`, `withdrawn`. В открытой многоместной вакансии могут быть наймы. Грейды — `junior`, `middle`, `senior`, форматы работы — `office`, `hybrid`, `remote`. Логические значения CSV записываются как `true` и `false`. Статус отклика и событие имеют разные значения. Например, статус `interview` соответствует событию `interviewed`. При расчёте покрытия учитываются пропуски статусов и просмотров. [Список событий и правила покрытия](../data/README.md#связи-и-расчёт)

## Публичная сводка

Объект `public/dashboard.json` содержит `as_of` (дата ISO), `company` (название) и массив `vacancies`. Аналитический модуль поддерживает дату среза 2026-11-28. Для другой даты потребуются наблюдения о статусах на эту дату. `public/insights.json` хранит текстовые разборы по `vacancy_id`. Браузер получает карточки из сводки и отобранные материалы разбора. [Подготовка и проверка разбора](AI_PIPELINE.md)

| Поля карточки | Содержание |
|---|---|
| `vacancy_id`, `role`, `grade`, `city`, `remote`, `status`, `published_at`, `closed_at`, `age_days`, `positions`, `salary_from`, `salary_to`, `description` | Данные вакансии и её объявления |
| `diagnostic_status`, `problem_category`, `problem_categories` | Состояние `problem`, `attention`, `normal` или `insufficient`, основная категория `visibility`, `attraction`, `profile`, `process` или `null`, список всех отмеченных категорий без повторов |
| `affected_stage`, `severity`, `priority_score`, `primary_metric`, `signal_strength`, `secondary_signals` | Этап, тяжесть, приоритет от 0 до 100 или `null`, основная метрика и сигналы |
| `actual_metrics`, `benchmark_metrics`, `benchmark_sample_size`, `benchmark_company_count`, `benchmark_segment`, `metric_details` | Наблюдаемые показатели и ориентиры. У каждой метрики общие поля дополняются её собственным определением, периодом, базой и сегментом сравнения |
| `funnel`, `funnel_transitions`, `profile`, `quality` | Счётчики `impressions`, `views`, `applies`, `invites`, `interviews`, `offers`, `hires`, пары наблюдаемых числителей и знаменателей для переходов, агрегированные доли и размеры выборок |
| `evidence`, `hypotheses`, `limitations` | Массивы строк с основаниями, гипотезами и ограничениями |
| `headline`, `short_problem`, `cause_with_evidence`, `next_action`, `recommendation`, `success_metric` | Строки с выводом, объяснением, рекомендацией и показателем успеха |
| `confidence_level`, `data_coverage`, `calculated_at`, `ai_insights` | Уверенность, доля покрытия и дата расчёта. `ai_insights` в числовой сводке имеет значение `null` |

Компания считает по категориям открытые вакансии в состояниях «Есть проблема» и «Требует внимания». Группа «Завершены» объединяет `closed` и `withdrawn`. При отсутствии оценки интерфейс показывает причину или пропуск.

## Видимость, ответственные стороны и примеры

CTR равен сумме `linked_views`, делённой на сумму `impressions` по дням и источникам, где измерены оба счётчика. Прямые переходы входят в `views` и исключаются из CTR. Нулевой или неизвестный знаменатель даёт `null`. Если за весь период нет измеренных просмотров, `funnel.views` равен `null`. Измеренный ноль остаётся числом. `salary_shown_in_card` фиксирует видимость вилки в превью независимо от доступных работодателю настроек. [Источники трафика и расчёт сумм](../data/README.md#связи-и-расчёт)

| Поля карточки | Содержание |
|---|---|
| `responsibility` | `employer`, `platform`, `shared`, `external` или `unknown`. Сторона, которая может провести проверку, или внешнее ограничение |
| `responsibility_evidence`, `additional_data_required` | Массивы наблюдаемых оснований и недостающих данных |
| `employer_action`, `platform_action` | Действия сторон, строка или `null`. Для завершённых вакансий оба поля пусты, а `next_action` даёт ретроспективное пояснение |
| `theoretical_gap`, `impact_unit` | Историческая разница с ориентиром на сопоставимой базе, число или `null`, и её единица |
| `projected_effect_7d`, `projection_basis`, `action_effect` | Сценарное число для открытой вакансии и его база. Эффект конкретного действия пока неизвестен |
| `candidates_needing_attention` | Число разных кандидатов с наблюдаемым нерешённым откликом возрастом от семи суток |
| `feedback_summary` | `review_count`, `applicant_count`, `respondent_count`, `respondent_share` и до трёх `excerpts` с датой и источником. Доля равна числу уникальных авторов, делённому на число уникальных откликнувшихся. При пропущенной связи с любым автором или нулевом знаменателе доля равна `null` |
| `applicant_examples` | До пяти связанных откликов из синтетических данных. Включают наблюдаемый статус, роль, уровень, стаж, навыки, ожидания, текст анкеты и различия с объявлением. При отсутствии откликов список пуст |

Примеры охватывают разные наблюдаемые профили и ожидания, а интерфейс показывает их по времени отклика. Идентификаторы кандидатов остаются в CSV. Аналитический модуль и модель получают исходные наблюдения и текстовые пакеты без публичных примеров.

У открытой вакансии `quality.responses_observed` и `quality.first_action_coverage` показывают базу наблюдаемой медианы. `applications_without_action` включает все отклики без первого действия в кабинете, а `mature_without_action` из них выделяет отклики возрастом от семи суток. `observed_waiting_candidates` считает разных кандидатов с нерешённым откликом возрастом от семи суток и известным статусом `new` или `viewed`. Группы пересекаются.

В `metric_details` для зрелой когорты указан срок ожидания. `benchmark_expanded_dimensions` перечисляет снятые ограничения сегмента. Для просрочки `benchmark_zero_count` показывает число сопоставимых вакансий с наблюдаемым нулём. При явном требовании к минимальному опыту `quality.explicit_experience` указывает число анкет с известным общим стажем и число достигших порога. Отдельные счётчики показывают те же числа среди совпадающих по роли и грейду. Анкеты указывают общую длительность стажа.

## Текст объявления и проверка цитаты

`description` точно совпадает с `vacancies.description` для того же `vacancy_id`. Заголовок карточки строится из роли и грейда. Вилка и формат берутся из отдельных полей. При копировании кабинет берёт исходное описание целиком.

Упаковщик добавляет `ai_input_hash` для подписанного среза. Для подсветки нужны флаг `observations[].highlight`, ссылка на объявление с тем же `vacancy_id` и дословная цитата. Уточнение действия `employer_action_refinement` содержит `text`, `source` и `quote`. Когда разбор отсутствует или устарел, в карточке остаётся исходное объявление. [Проверка пакета и архива](AI_PIPELINE.md)
