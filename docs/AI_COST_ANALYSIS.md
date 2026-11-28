# Экономика AI-диагностики найма

Срез цен на 28 ноября 2026 года. Суммы в USD, отдельно есть расчёт для РФ.

<!-- begin decision -->

**Начать с выборочного обновления и пилота на аренде. Закупку GPU отложить.** В симуляции суточный пик составил **121**. За 36 месяцев при окне 8 часов покупка узлов с RTX 3090 впервые дешевле Astra Batch при **633 заданиях в сутки**, а аренды таких же узлов — при **79 014**. На расчётной сетке до 1 млн заданий в сутки покупка не дешевле Qwen Batch. [Пороги](../research/ai_economics/break_even.csv)

<!-- end decision -->

Для пилота сравнить на одних и тех же пакетах недорогой Batch API в допустимом регионе, Astra Batch и Qwen3.6-27B Q4 на арендованной RTX 3090. Если HR-тексты должны оставаться внутри инфраструктуры, сравнивать варианты внутри контура. К закупке вернуться после замеров качества, размера очереди, скорости и полной цены принятого результата.

## Какая очередь получается

<!-- begin queue -->

Выборочные правила дали **8 889 заданий за 181 день** (2,86% от ежедневного пересчёта). Суточный p95 — 96. Astra Batch стоил бы **$140,84** за эту очередь и $4 929,40 за ежедневный пересчёт.

<!-- end queue -->

Разбор запускается при публикации, после трёх новых добровольных отзывов или при переходе наблюдаемой 14-дневной конверсии в другой диапазон. Для сигнала конверсии нужны семь измеренных дней и 200 просмотров. Низкий диапазон включается при ≤1%, снимается при ≥2%. В день учитывается максимум одно задание на вакансию, до дня закрытия. История правок текста недоступна. [Правила и контрольный пересчёт](../research/ai_economics/AUDIT.md) · [очередь по дням](../research/ai_economics/historical_queue.csv) · [режимы обновления](../research/ai_economics/workload_policies.csv)

![Число заданий в день при выборочном и полном обновлении](../research/ai_economics/charts/09-incremental.svg)

## Сколько стоит API

<!-- begin api -->

Оценка по тарифам без платных вызовов. Суммы в USD.

| Модель и режим | 1 000 заданий | 6 000 вакансий | 1 846 открытых |
|---|---|---|---|
| gpt-6.2-astra · standard | 31,689 | 190,14 | 58,50 |
| gpt-6.2-astra · batch | 15,845 | 95,07 | 29,25 |
| gpt-6.2-sol · batch | 3,961 | 23,77 | 7,31 |
| claude-sonnet-5-5 · batch | 3,961 | 23,77 | 7,31 |
| gemini-3.8-flash · batch | 1,485 | 8,91 | 2,74 |
| deepseek-flash · offpeak | 0,553 | 3,32 | 1,02 |
| openai/gpt-oss-20b · standard (Groq) | 0,276 | 1,66 | 0,51 |
| qwen3.7-flash · batch | 0,047 | 0,28 | 0,09 |

Разбор 18 сохранённых пакетов оценён в $0,570 на Astra Standard, $0,285 на Astra Batch и $0,00084 на Qwen Flash Batch.

<!-- end api -->

Qwen Flash Batch в таблице использует пекинский тариф с `body.enable_thinking=false`. Допустимость региона, обработку данных и условия для юрлица проверяют перед пилотом. У OpenAI Batch окно 24 часа, поэтому для срока 4–8 часов нужна отдельная проверка маршрута и квот. [Alibaba Batch](https://www.alibabacloud.com/help/en/model-studio/batch-inference) · [OpenAI Batch](https://developers.openai.com/api/docs/guides/batch) · [условия провайдеров](../research/ai_economics/PROVIDERS.md) · [38 тарифов](../research/ai_economics/api_pricing.csv) · [цены за задачу](../research/ai_economics/api_unit_cost.csv) · [квоты и размеры пакетов](../research/ai_economics/api_capacity.csv)

## Когда окупится покупка GPU

<!-- begin tco -->

**5 000 заданий в сутки, окно 8 ч.** Qwen3.6-27B Q4 на 2 RTX 3090. Суммарные расходы в USD при нулевой стоимости перепродажи.

| Месяцы | Покупка | Свои свободные GPU | Аренда | Astra Batch | Qwen Flash Batch |
|---|---|---|---|---|---|
| 12 | 8 393 | 3 293 | 2 468 | 28 520 | 84 |
| 24 | 11 687 | 6 587 | 4 935 | 57 041 | 169 |
| 36 | 14 980 | 9 880 | 7 403 | 85 561 | 253 |
| 48 | 18 273 | 13 173 | 9 870 | 114 081 | 337 |
| 60 | 21 567 | 16 467 | 12 338 | 142 601 | 421 |

[Полная таблица TCO](../research/ai_economics/tco.csv)

<!-- end tco -->

<!-- begin payback -->

При этой нагрузке простой срок окупаемости покупки относительно Astra Batch — **2,43 месяца**, если локальная модель пройдёт проверку качества. Аренда и Qwen Flash Batch стоят в месяц меньше локального OPEX, поэтому окупаемости относительно них при этой нагрузке нет. [Окупаемость по конфигурациям](../research/ai_economics/payback.csv)

<!-- end payback -->

Покупка учитывает весь узел, эксплуатацию, замену по сроку службы и остаточную стоимость. Для свободного парка считаются дополнительные денежные расходы, для аренды — оплаченные часы с загрузкой весов, диски, трафик и сопровождение. [Параметры сметы](../research/ai_economics/economics_config.json) · [оборудование и аренда](../research/ai_economics/HARDWARE.md) · [рублёвая смета для пяти конфигураций](../research/ai_economics/regional_rub.csv)

![Сравнение восьми пар модели и GPU по месячной цене аренды и покупки при 5 000 заданиях в сутки](../research/ai_economics/charts/07-local-models.svg)

<!-- begin scale -->

Расчётная скорость Qwen3.6-27B на одной RTX 3090 — **593 зад./ч**. Обработка 6 000 заданий за 8 ч требует 2 GPU, 1 млн за 8 ч — 215 GPU без резерва. [Варианты моделей](../research/ai_economics/MODELS.md) · [скорости восьми конфигураций](../research/ai_economics/throughput_scenarios.csv) · [парк для разных окон](../research/ai_economics/gpu_capacity.csv)

<!-- end scale -->

<!-- begin sensitivity -->

При 5 000 заданиях в сутки покупка обходится в **$416/мес.** за 36 месяцев. Сопровождение втрое дороже поднимает расход до $816, ещё 512 токенов рассуждения — до $648, удвоение цены электричества — до $457. Вдвое меньшая скорость требует 3 GPU. [Сценарии](../research/ai_economics/sensitivity.csv)

<!-- end sensitivity -->

![Как изменится месячная цена покупки при изменении одного параметра](../research/ai_economics/charts/11-sensitivity.svg)

<!-- begin cascades -->

**Каскад.** Qwen Batch для всех заданий и Astra Batch для 10% сложных случаев стоят $245/мес. при 5 000 заданиях в сутки. Долю эскалации нужно измерить. Две последовательные Batch-очереди могут занять два окна провайдера. [Расходы каскадов](../research/ai_economics/cascade.csv)

<!-- end cascades -->

## На чём держится оценка

<!-- begin market -->

Синтетический рынок охватывает 150 компаний и 6 000 вакансий. Для оценки длины запроса взяты все 18 сохранённых вакансий одного работодателя и видимые ответы. Это выборка портфеля. Общерыночная оценка переносит его средние длины на остальные вакансии. [Профиль рынка](../research/ai_economics/market_profile.json)

<!-- end market -->

Python считает метрики. Модель получает выбранные описания, отзывы, агрегаты и разрешённое действие. Запрос обходится без резюме и имён. Цены опираются на длины входа со схемой и надбавкой 32 токена, видимый ответ и сценарные токены рассуждения. База предполагает нулевое использование кэша, 3% платных повторов и 98% итоговой приёмки. Качество и фактический `usage` для альтернатив измерит пилот. [Пакеты](../ai/inputs.json) · [инструкция](../ai/prompt.md) · [схема](../research/ai_economics/output_schema.json) · [длины и процентили](../research/ai_economics/token_statistics.csv) · [разброс цены](../research/ai_economics/token_uncertainty.csv) · [версии и SHA-256](../research/ai_economics/corpus_hash.json)

Сохранённые ответы прошли проверку формы и источников. Предложенный порог пилота — 18/18 автоматических проверок, ноль критических ошибок и минимум 16/18 полезных рекомендаций по оценке обоих HR-экспертов. Числа и причинные утверждения в свободном тексте проверяют эксперты. Стоимость принятого результата равна затратам на все попытки, делённым на число прошедших обе проверки карточек. [Протокол пилота](../research/ai_economics/EVALUATION.md) · [18 заданий](../research/ai_economics/evaluation_dataset.jsonl)

[Реестр источников](../research/ai_economics/sources.md)

<details>
<summary>Стоимость при росте нагрузки, TCO, окупаемость и формулы расчёта</summary>

![Месячные расходы при разных объёмах обработки](../research/ai_economics/charts/03-scale.svg)

![Совокупная стоимость API, аренды и собственного оборудования](../research/ai_economics/charts/04-tco.svg)

![Пороги нагрузки для сравниваемых вариантов](../research/ai_economics/charts/06-break-even.svg)

Одна попытка API стоит `[(I − H − W) × Pвход + H × Pчтение + W × Pзапись + (V + R) × Pвыход] / 1 000 000`. I — весь вход, H и W — чтение и запись кэша, V — видимый ответ, R — скрытое рассуждение. Если `output_tokens` включает R, итог берётся один раз. Платное хранение кэша считается отдельно. Снимок рассчитан на вход до 32 000 токенов. Для большего входа нужен прайс со ступенью `max_input_at_price`, для проверки кэша — `--cache-target PROVIDER MODEL MODE`. [Правила кэша OpenAI](https://developers.openai.com/api/docs/guides/prompt-caching)

Время локальной попытки равно `вход / prefill + (видимый выход + reasoning) / decode`. Повторы округляются вверх для расчёта вместимости. Простая окупаемость равна CAPEX / (месячные расходы альтернативы − месячный локальный OPEX) при положительной разнице. Покупка сравнивается в целых узлах, поэтому добавление новой машины может временно убрать выигрыш. [Параметры](../research/ai_economics/economics_config.json) · [публичные замеры](../research/ai_economics/inference_benchmarks.csv) · [аудит формул](../research/ai_economics/AUDIT.md)

```sh
python -X utf8 scripts/estimate_ai_cost.py
python -X utf8 scripts/estimate_ai_cost.py --out research/ai_economics
python -X utf8 scripts/estimate_ai_cost.py --vacancies 50000 --changed-percent 10 --window-hours 4 --reasoning-tokens 512 --throughput-multiplier 0.5 --out .qa/economics-stress
python -X utf8 scripts/plot_ai_economics.py
python -X utf8 scripts/render_ai_economics_report.py
python -X utf8 scripts/evaluate_ai_economics.py public/insights.json
python -X utf8 -m pytest tests/test_ai_economics.py -q
```

Для диаграмм нужны Matplotlib и NumPy, для проверки схемы — jsonschema. Для повторной токенизации сначала восстановите рынок командой из README. Нужны tiktoken 0.14.0, tokenizers, словари o200k и локальный `tokenizer.json` Qwen3.6-27B-FP8. [Токенизатор Qwen](https://huggingface.co/Qwen/Qwen3.6-27B-FP8/resolve/main/tokenizer.json) · [tiktoken](https://github.com/openai/tiktoken)

```sh
python -X utf8 scripts/profile_ai_economics.py --data data --qwen-tokenizer /path/to/tokenizer.json
```

[Первичная обработка](../research/ai_economics/charts/01-market-api.svg) · [цена принятой карточки](../research/ai_economics/charts/02-unit.svg) · [месячный бюджет](../research/ai_economics/charts/03-scale.svg) · [TCO](../research/ai_economics/charts/04-tco.svg) · [окупаемость](../research/ai_economics/charts/05-payback.svg) · [пороги](../research/ai_economics/charts/06-break-even.svg) · [парк GPU](../research/ai_economics/charts/08-gpus.svg) · [каскады](../research/ai_economics/charts/10-cascade.svg)

</details>
