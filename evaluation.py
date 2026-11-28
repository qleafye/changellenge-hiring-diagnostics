"""Offline evaluation. Closed scenario labels enter only after predictions are fixed."""
from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path
from statistics import median

from analytics import AS_OF, ROOT, Market, diagnose, eligible, load_observations, records

LABELS = {
    "visibility": {"low_visibility", "low_search_demand", "low_listing_ctr", "platform_delivery_failure"},
    "attraction": {"salary_below_market", "salary_mismatch", "no_remote", "weak_text",
                   "inflated_requirements", "low_conversion_unattributed"},
    "profile": {"misleading_text"},
    "process": {"slow_recruiter", "hr_ignores", "screening_filter_too_strict", "low_company_rating"},
}
QUALITY_LABELS = {"low_status_coverage", "recently_published", "insufficient_exposure_data", "withdrawn_requisition"}
NAMES = {"visibility": "Видимость", "attraction": "Привлекательность",
         "profile": "Профиль аудитории", "process": "Процесс"}
STATUS = {"problem": "Есть проблема", "attention": "Внимание", "normal": "В норме", "insufficient": "Недостаточно данных"}


def scores(predicted, expected):
    tp = len(predicted & expected)
    fp = len(predicted - expected)
    fn = len(expected - predicted)
    def divide(a, b):
        return a / b if b else None
    return (tp, fp, fn, divide(tp, tp + fp), divide(tp, tp + fn), divide(2 * tp, 2 * tp + fp + fn))


def value_text(value):
    return f"{value:.3f}".replace(".", ",") if value is not None else "—"


def table_row(title, predicted, expected):
    tp, fp, fn, precision, recall, f1 = scores(predicted, expected)
    return f"| {title} | {tp} | {fp} | {fn} | {value_text(precision)} | {value_text(recall)} | {value_text(f1)} |"


def backlog_audit(observations, demo):
    metric = "share_unprocessed_7d"
    external = [obs for obs in observations if obs.row["company_id"] != "c01"]
    peers = [obs for obs in external if obs.row["status"] != "withdrawn" and eligible(obs, metric)]
    rates = [obs.values[metric] for obs in peers]
    zero, full = rates.count(0), rates.count(1)
    companies = len({obs.row["company_id"] for obs in peers})
    withdrawn = sum(obs.row["status"] == "withdrawn" for obs in external)
    n = sum(obs.bases[metric] for obs in peers)
    late = sum(obs.quality["mature_without_timely_decision"] for obs in peers)
    percent = lambda value: "—" if value is None else f"{100*value:.1f} %".replace(".", ",")
    lines = ["### Почему медиана просрочки равна нулю", "",
             f"Число вакансий других работодателей — {len(external)}. Исключены снятые ({withdrawn}) и открытые или закрытые "
             f"с менее чем 10 зрелыми откликами ({len(external) - withdrawn - len(peers)}). В итоговой базе {companies} компаний, "
             f"число вакансий — {len(peers)}. Для каждого отклика отводится 168 часов от подачи до приглашения или отказа на скрининге. "
             "Наблюдение заканчивается в день закрытия, снятия или среза. Более свежие отклики из знаменателя исключены.", "",
             f"Вакансий с нулевой долей просрочки — {zero}, с долей между 0 и 100 % — {len(peers)-zero-full}, "
             f"с долей 100 % — {full}. Медиана по вакансиям — {percent(median(rates) if rates else None)}. "
             f"При объединении откликов доля составила бы {percent(late/n if n else None)} ({late} из {n}). "
             "В кабинете каждая вакансия вносит в медиану одно наблюдение независимо от числа откликов.", "",
             "Такая концентрация связана с устройством синтетического рынка. В обычном процессе генератор фиксирует "
             "решение через 2–48 часов, при замедленном разборе через 80–130 часов. Оба интервала короче недели. "
             "В сценарии игнорирования решения отсутствуют или приходятся на 192–320 часов. "
             "Поэтому медиана 0 % описывает именно этот срез. Норматив для реального работодателя из него вывести нельзя.", "",
             "По каждой вакансии демонстрационной компании ниже приведён фактически выбранный сегмент. Формат снимается "
             "сначала в той же возрастной группе и городе. При недостатке наблюдений допускаются все сроки публикации, "
             "затем несколько городов и, в последнюю очередь, несколько уровней. Семидневное окно и минимум 10 зрелых "
             "откликов на вакансию действуют при любом расширении.", "",
             "| Вакансия | Зрелые отклики | Сегмент | Снятые ограничения | Вакансии / компании | С нулём | P25 / медиана / P75 |",
             "|---|---:|---|---|---:|---:|---|"]
    labels = {"remote": "формат", "age": "срок публикации", "city": "город", "grade": "уровень"}
    for key, result in demo.items():
        detail = result["metric_details"][metric]
        expanded = ", ".join(labels[k] for k in detail["benchmark_expanded_dimensions"]) or "нет"
        distribution = " / ".join(percent(x) for x in (detail.get("benchmark_p25"), result["benchmark_metrics"][metric], detail.get("benchmark_p75")))
        lines.append(f"| {key} | {detail['denominator']} | {detail['benchmark_segment']} | {expanded} | "
                     f"{detail['benchmark_sample_size']} / {detail['benchmark_company_count']} | "
                     f"{detail.get('benchmark_zero_count', '—')} | {distribution} |")
    return lines


def funnel_audit(demo):
    lines = ["### Сверка переходов по 18 вакансиям", "",
             "В ячейке указаны числитель / знаменатель. Для открытия карточки берутся переходы, связанные с показом, "
             "и показы в те же дни в поиске и рекомендациях. Для отклика учитываются дни с измеренными просмотрами. "
             "Остальные сквозные переходы включают все наблюдавшиеся этапы в период публикации. "
             "В отдельных диагностических когортах учитываются зрелость и известность статуса.", "",
             "| Вакансия | Открытия / показы | Отклики / просмотры | Приглашения / отклики | Интервью / приглашения | Предложения / интервью | Наймы / предложения |",
             "|---|---:|---:|---:|---:|---:|---:|"]
    keys = ("linked_ctr", "view_to_apply", "apply_to_invite", "invite_to_interview", "interview_to_offer", "offer_to_hire")
    def fraction(obj):
        return f"{obj['numerator']} / {obj['denominator']}" if obj["numerator"] is not None else "—"
    for key, vacancy in demo.items():
        lines.append(f"| {key} | " + " | ".join(fraction(vacancy["funnel_transitions"][k]) for k in keys) + " |")
    lines.extend(["", "| Вакансия | Приглашения за 7 суток | Интервью за 21 сутки | Предложения за 7 суток | Наймы за 7 суток |",
                  "|---|---:|---:|---:|---:|"])
    for key, vacancy in demo.items():
        lines.append(f"| {key} | " + " | ".join(fraction(vacancy["metric_details"][k]) for k in keys[2:]) + " |")
    if "v0001" in demo:
        example = demo["v0001"]
        f, m, t = example["funnel"], example["metric_details"], example["funnel_transitions"]
        raw, cohort = t["invite_to_interview"], m["invite_to_interview"]
        lines.extend(["", f"Для v0001 ({example['published_at'][:10]} — {cohort['period_end']}) число просмотров страницы — "
                      f"{f['views']}, прямых просмотров — {f['direct_views']}. Доля открытий по показам использует {fraction(t['linked_ctr'])}. "
                      f"Число возможностей показа в среднем за день равно {fraction(m['opportunities_per_day'])}, "
                      f"число состоявшихся показов в день — {fraction(m['impressions_per_day'])}. "
                      f"Сквозной переход из приглашения в интервью — {fraction(raw)}, в зрелой когорте — {fraction(cohort)}. "
                      f"Для диагностического сравнения этого перехода требуется минимум 8 зрелых приглашений и известные статусы "
                      "как минимум у 70 % приглашённых."])
    lines.extend(["", "Если наборы измеренных дней расходятся, просмотры по прямым ссылкам и связанные открытия "
                  "не складываются в общий счётчик. В публичном JSON это различие отражает поле "
                  "`quality.view_sources_aligned`. В `metric_details` и `funnel_transitions` для каждой величины "
                  "приведены период, формула и таблицы-источники. При нулевом знаменателе доля отсутствует.",
                  "", "### Критичность и очередь", "",
                  "Категории вакансии формируются из основного и дополнительных диагностических сигналов. Внутри категории "
                  "вакансия учитывается один раз. Один работодатель может увидеть одну вакансию в нескольких категориях. "
                  "Критичность определяется силой основного отклонения по действующим порогам: низкая — от 1 до 1,5, "
                  "средняя — от 1,5 до 2, высокая — от 2. При отсутствии сигнала оценка отсутствует. "
                  "Сортировка открытых вакансий дополнительно учитывает объём наблюдений и уверенность."])
    return lines


def evaluate(folder):
    observations = load_observations(folder, AS_OF)
    market = Market(observations)
    predicted = set()
    primary = set()
    statuses = Counter()
    demo = {}
    owner_counts = Counter()
    owners = {}
    insuff = set()
    ids = {obs.row["vacancy_id"] for obs in observations}
    for obs in observations:
        result = diagnose(obs, market, AS_OF)
        key = result["vacancy_id"]
        status = result["diagnostic_status"]
        owner_counts[result["responsibility"]] += 1
        owners[key] = result["responsibility"]
        statuses[status] += 1
        if status == "insufficient":
            insuff.add(key)
        if result["problem_category"]:
            primary.add((key, result["problem_category"]))
        predicted.update((key, secondary["category"]) for secondary in result["secondary_signals"])
        if obs.row["company_id"] == "c01":
            demo[key] = result
    predicted |= primary

    # The model has already processed every vacancy before the evaluator opens the labels.
    truth, realized = {}, {}
    for row in records(folder, "ground_truth"):
        key = row["vacancy_id"]
        truth[key] = set(filter(None, row["injected_problems"].split(";")))
        if row.get("realized_signals"):
            realized[key] = json.loads(row["realized_signals"])
    if set(truth) != ids:
        raise ValueError("Vacancy keys in the evaluation population and labels differ")
    unexpected = set().union(*truth.values()) - set().union(*LABELS.values(), QUALITY_LABELS)
    if unexpected:
        raise ValueError(f"Labels without a documented evaluation policy: {unexpected}")
    expected = {(key, category) for key, tags in truth.items() for category, group in LABELS.items() if tags & group}
    return report(ids, expected, predicted, primary, statuses, demo, truth, insuff, realized, owners, owner_counts,
                  backlog_audit(observations, demo) + [""] + funnel_audit(demo))


def report(ids, expected, predicted, primary, statuses, demo, truth, insuff, realized, owners, owner_counts, audit):
    lines = [
        "# Оценка диагностики", "",
        f"На {len(ids)} синтетических вакансиях micro-F1 составил {value_text(scores(predicted, expected)[-1])} "
        f"по всем сигналам и {value_text(scores(primary, expected)[-1])} по основному выводу. "
        f"Срез на {AS_OF.isoformat()}, в демонстрационном портфеле {len(demo)} вакансий компании c01.",
        "", "## Как читать результаты", "",
        "Единица оценки — пара «вакансия, категория». Положительный прогноз означает основной или дополнительный сигнал, "
        "преодолевший порог внимания. Несколько сигналов одной категории дают один прогноз. Повторный подсчёт только по основному сигналу показывает результат первого вывода в интерфейсе.",
        "", "TP означает совпадение диагноза с заложенной категорией, FP — сигнал без такой категории, FN — пропущенную категорию. "
        "Precision = TP / (TP + FP), recall = TP / (TP + FN), F1 = 2TP / (2TP + FP + FN). Прочерк означает нулевой знаменатель. "
        "Вакансии со статусом «Недостаточно данных» остаются в общей выборке. Заложенные в них категории засчитываются как пропуски.",
        "", "| Категория | TP | FP | FN | Precision | Recall | F1 |", "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for key in LABELS:
        lines.append(table_row(NAMES[key], {p for p in predicted if p[1] == key}, {e for e in expected if e[1] == key}))
    lines.extend([table_row("Все категории, micro", predicted, expected),
                  table_row("Только основной вывод, micro", primary, expected), ""])
    if realized:
        measurable = {key for key, r in realized.items()
                      if r["active_days"] >= 7 and r["observed_view_days"] >= 0.75 * r["active_days"]
                      and r["views_vs_simulated_baseline"] is not None}
        traffic_loss = {key for key in measurable if realized[key]["views_vs_simulated_baseline"] < 0.60}
        alarms = {key for key in measurable if (key, "visibility") in predicted}
        lines.extend(["### Наблюдаемое проявление сценария", "",
                      f"Для {len(measurable)} вакансий есть минимум неделя публикации, покрытие просмотров от 75 % и базовый трафик симулятора. "
                      "Отдельный эталон потери видимости — фактически получено менее 60 % просмотров относительно обычного трафика для тех же роли, формата и дат. "
                      "В диагностике этот контрфактический ориентир недоступен. Для остальных категорий генератор не сохраняет сопоставимый альтернативный исход.",
                      "", "| Сигнал | TP | FP | FN | Precision | Recall | F1 |", "|---|---:|---:|---:|---:|---:|---:|",
                      table_row("Проявившаяся потеря видимости", alarms, traffic_loss), "",
                      "В таблице ниже приведены медианы фактических показателей среди вакансий с заданной причиной. "
                      "Группы разделены по тому, обнаружила ли диагностика соответствующую категорию. Проценты и часы задают масштаб отклонений без дополнительной бинарной разметки.",
                      "", "| Причина | Наблюдаемый показатель | Сигнал, медиана (n) | Пропуск, медиана (n) |", "|---|---|---:|---:|"])
        for tag, category, metric, label, factor in (
            ("salary_below_market", "attraction", "observed_view_to_apply", "Отклики от просмотров, %", 100),
            ("no_remote", "attraction", "observed_view_to_apply", "Отклики от просмотров, %", 100),
            ("misleading_text", "profile", "share_relevant", "Релевантные резюме, %", 100),
            ("slow_recruiter", "process", "avg_hours_to_first_action", "Среднее время до действия, ч", 1),
            ("hr_ignores", "process", "share_unprocessed_7d", "Просроченные решения, %", 100),
        ):
            cells = []
            for detected in (True, False):
                sample = [r[metric] * factor for key, r in realized.items() if tag in truth[key]
                          and r[metric] is not None and ((key, category) in predicted) == detected]
                cells.append(f"{median(sample):.1f} ({len(sample)})".replace(".", ",") if sample else "— (0)")
            lines.append(f"| `{tag}` | {label} | {cells[0]} | {cells[1]} |")
        lines.append("")
    demo_ids = set(demo)
    lines.append("### Демонстрационная компания")
    lines.extend(["", "| Категория | TP | FP | FN | Precision | Recall | F1 |", "|---|---:|---:|---:|---:|---:|---:|"])
    lines.append(table_row("Все категории, micro", {p for p in predicted if p[0] in demo_ids}, {e for e in expected if e[0] in demo_ids}))
    lines.extend(["", "| Вакансия | Заложенные категории | Наблюдаемый основной сигнал | Статус | Зона проверки | Теоретический разрыв | Сценарий на неделю | Ожидают решения в кабинете |",
                  "|---|---|---|---|---|---:|---:|---:|"])
    for key, result in demo.items():
        expected_names = ", ".join(NAMES[cat] for cat in LABELS if (key, cat) in expected)
        def outcome(field):
            value = result[field]
            return f"{value:g} {result['impact_unit']}".replace(".", ",") if value is not None else "—"
        pending = result["candidates_needing_attention"]
        lines.append(f"| {key} | {expected_names or '—'} | {result['success_metric'] or '—'} | {STATUS[result['diagnostic_status']]} "
                     f"| {result['responsibility']} | {outcome('theoretical_gap')} | {outcome('projected_effect_7d')} | {pending if pending is not None else '—'} |")
    lines.extend(["", *audit, "", "### Проверка распределения ответственности", "",
                  "Зона проверки определяется на каждом наблюдении отдельно. Число карточек по всему срезу — "
                  + ", ".join(f"{key} {owner_counts[key]}" for key in ("employer", "platform", "shared", "external", "unknown")) + ".",
                  "Ни назначенное действие, ни совпадение с меткой симулятора не измеряют причинный эффект. "
                  "Следующая проверка использует только вакансии с выделенными сценариями трафика. Для остальных правил нет независимой разметки ответственности.",
                  "", "| Заложенные условия | Ожидаемая зона | Совпадения | Проверено |", "|---|---|---:|---:|"])
    for label, owner, description in (
            ({"low_search_demand"}, "external", "Спрос сегмента"),
            ({"low_listing_ctr"}, "employer", "Превью без вилки и низкий CTR"),
            ({"platform_delivery_failure"}, "platform", "Ошибки выдачи"),
            ({"low_listing_ctr", "platform_delivery_failure"}, "shared", "Ошибки выдачи и слабый CTR карточки")):
        members = [key for key, tags in truth.items() if tags & {"low_search_demand", "low_listing_ctr", "platform_delivery_failure"} == label]
        lines.append(f"| {description} | {owner} | {sum(owners[key] == owner for key in members)} | {len(members)} |")
    lines.extend(["", "Для отклонённых на скрининге резюме результат интервью неизвестен. "
                  "При сравнении долей приглашений мы проверяем критерии и отбор в исходные группы. "
                  "Зафиксированное первое действие не охватывает звонки и переписку вне кабинета. "
                  "Причины отказов от оффера учитываются только в записях о таких отказах.", ""])
    counts = ", ".join(f"«{STATUS[key]}» — {statuses[key]}" for key in STATUS)
    lines.extend(["", f"По всем работодателям статусы распределились так: {counts}.",
                  f"При воздержании от диагноза пропущено {sum(key in insuff for key, category in expected)} пар с заложенной категорией.",
                  "", "## Что содержат эталонные метки", ""])
    for key, tags in LABELS.items():
        lines.append(f"- **{NAMES[key]}** — " + ", ".join(f"`{tag}`" for tag in sorted(tags)) + ".")
    lines.extend(["", "Низкий рейтинг работодателя отнесён к процессу, поскольку в симуляторе рейтинг влияет на принятие оффера. "
                  "Две зарплатные метки одной вакансии дают одну категорию привлекательности. Неполные статусы, недавняя публикация, неполная экспозиция и снятие вакансии описывают качество измерения или исход. Они не образуют пятую категорию.",
                  "", "## Откуда берутся цифры в кабинете", "",
                  "- Горизонт от даты публикации до конца дня закрытия, снятия или среза. Показаны наблюдаемые события, включая отказы. Средние просмотры за день и конверсия в отклик используют только дни с измеренными просмотрами. Для сравнения нужны семь активных дней и покрытие просмотров от 75 %. Нулевые просмотры считаются наблюдением.",
                  "- Базовый профиль учитывает профессию, заявленный уровень и типичный стаж уровня. Если в объявлении указан минимум опыта, отдельно считаются отклики с общим стажем от этого минимума среди всех заполненных анкет и среди анкет той же профессии и уровня. Коммерческий стаж отдельно не измеряется. Зарплатные ожидания сравниваются при известной верхней границе вилки.",
                  "- Доля приглашений за семь суток и просрочка используют только отклики с полным семидневным окном. Просмотр рекрутером без решения оставляет отклик в просрочке. Медиана первого действия берётся среди откликов с наблюдаемым действием. Для рассмотренных совпадающих профилей отдельно измеряется доля приглашений.",
                  "- Разрыв приглашений по оформлению проверяется только среди рассмотренных релевантных резюме. Нужны 8 решений в группе с оценкой оформления 4–5 и 12 в группе до 3. Разрыв сравнивается с типичным разрывом у других работодателей. Навыки и состав этих групп могут различаться, поэтому уверенность в такой гипотезе низкая. Этот показатель добавлен при исследовании демонстрационного среза. Результат оценки на том же seed требует независимой проверки.",
                  "- Конверсия приглашения в интервью использует 21-дневную когорту, переход интервью в оффер и оффера в найм — семидневные когорты. Конверсия оффера по известным решениям равна числу наймов, делённому на сумму наймов и отказов от оффера. Поздние когорты включают отклики с наблюдаемым конечным статусом. Медианы дней рассчитаны по состоявшимся парам событий. При покрытии статусов после приглашения ниже 70 % поздние этапы исключаются из диагностики.",
                  "- Для каждой метрики считаются медианы открытых и закрытых наймом вакансий остальных работодателей с достаточным знаменателем по этой метрике. Для формата работы считается доля удалённых вакансий. Приоритет отдан сопоставимым роли, грейду, городу, формату и длительности публикации (до 14, 15–45, свыше 45 дней). Иерархия расширяет выборку, последовательно снимая ограничения. Цель — 30 вакансий от 10 компаний. Слабая база допускает только низкую уверенность от 8 вакансий и 3 компаний. Для контекста зарплаты допустимы 4 вакансии трёх компаний с той же ролью, грейдом и городом. География просмотров сохраняется при расширении.",
                  "- Сила сигнала учитывает относительный разрыв с рынком, для долей также размер наблюдаемой базы. Порог внимания равен 1, порог проблемы — 1,5. Для сортировки открытых вакансий с достаточными данными рассчитывается внутренний балл до 100. У здоровой открытой вакансии он равен нулю. Для общей оценки «В норме» требуются не менее семи дней публикации, три измеримые категории и минимум 75 % дней с измеренными просмотрами. При меньшем покрытии сохраняются сигналы независимо измеренных этапов. Исторический отчёт и недозревшая вакансия не имеют оценки приоритета. Сначала показывается сигнал верхнего этапа, если одновременно выявлены высокая доля ошибок и низкая доля доставленных показов. В иных случаях выбирается наибольшее отклонение относительно порога. При достаточных данных остальные сигналы сохраняются в карточке.",
                  "- Для верхних этапов обязательны совпадение роли, грейда, города и возрастной группы. Для CTR нужны парные измерения переходов и показов на обеих поверхностях. Прямые просмотры в CTR не входят. Для ошибок и доли доставки нужны парные возможности показа. Минимальное покрытие — 75 % дней. Спрос измеряется сессиями сегмента до подбора конкретной карточки. Ориентир спроса — медиана минимум 14 измеренных дней из 28 до публикации.",
                  "- Исторический разрыв равен отклонению от медианы на прежнем знаменателе. Исключение — разница медиан времени в часах. Сценарий на 7 дней используется только для открытой вакансии с двумя полными неделями измерений, достаточной базой и изменением объёма трафика не более чем на 25 %. Предполагается сохранение текущих условий и достижение ориентира. Для причинного эффекта действия нужна отдельная проверка. Количество ожидающих — уникальные кандидаты с известным текущим статусом «новый» или «просмотрен», без решения за полные семь суток в открытой вакансии.",
                  "", "## Ограничения проверки", "",
                  "Результат измеряет восстановление заложенных категорий на одном синтетическом срезе. Случайная вариация способна дать наблюдаемый разрыв в здоровой вакансии, а заложенная причина может слабо проявляться в фактических событиях. Редкие решения по офферам, пересечение нескольких причин и короткие сроки ограничивают полноту. Чтобы подтвердить эффект действий работодателя, потребуется проверка на независимых реальных данных.",
                  "", "Пример полного расчёта для основного среза (seed 42) из корня репозитория. Для другого прогона передайте его seed и каталог при генерации, затем укажите этот каталог через --data-dir и отдельный файл через --output при оценке.", "",
                  "```sh", "python -X utf8 generate.py --size full", "python -X utf8 analytics.py",
                  "python -X utf8 evaluation.py", "python -X utf8 -m unittest discover -s tests -p test_analytics.py", "```", ""])
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=ROOT / "data")
    parser.add_argument("--output", type=Path, default=ROOT / "docs/EVALUATION.md")
    args = parser.parse_args()
    result = evaluate(args.data_dir)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(result, encoding="utf-8")
    print(args.output)


if __name__ == "__main__":
    main()

