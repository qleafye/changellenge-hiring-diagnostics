"""Refresh the decision report from the published economics tables."""

import re

from profile_ai_economics import OUT, ROOT, read_csv, read_json


def f(value, digits=0):
    if value in ("", None):
        return "—"
    return f"{float(value):,.{digits}f}".replace(",", " ").replace(".", ",")


def table(columns, rows):
    return "\n".join([
        "| " + " | ".join(columns) + " |",
        "|" + "|".join("---" for _ in columns) + "|",
        *["| " + " | ".join(map(str, row)) + " |" for row in rows],
    ])


def main():
    market = read_json(OUT / "market_profile.json")
    corpus = read_json(OUT / "corpus_hash.json")
    config = read_json(OUT / "economics_config.json")
    prices = list(read_csv(OUT / "api_unit_cost.csv"))
    node_id = "qwen27_3090"

    def quote(model, mode, provider=None):
        return next(
            row for row in prices
            if row["model"] == model and row["mode"] == mode
            and (provider is None or row["provider"] == provider)
        )

    strong, batch, cheap = [quote(*config[key]) for key in ("strong", "batch", "budget")]
    thresholds = {
        row["alternative"]: row
        for row in read_csv(OUT / "break_even.csv")
        if row["config"] == node_id
    }
    peak = max(int(row["unique_jobs"]) for row in read_csv(OUT / "historical_queue.csv"))
    queue = market["queue_totals"]
    jobs_share = f(100 * queue["unique_jobs"] / queue["active"], 2)
    blocks = {}
    blocks["decision"] = f"""**Начать с выборочного обновления и пилота на аренде. Закупку GPU отложить.** В симуляции суточный пик составил **{f(peak)}**. За 36 месяцев при окне 8 часов покупка узлов с RTX 3090 впервые дешевле Astra Batch при **{f(thresholds['batch']['first_jobs_day'])} заданиях в сутки**, а аренды таких же узлов — при **{f(thresholds['rent']['first_jobs_day'])}**. На расчётной сетке до 1 млн заданий в сутки покупка не дешевле Qwen Batch. [Пороги](../research/ai_economics/break_even.csv)"""
    blocks["queue"] = f"""Выборочные правила дали **{f(queue['unique_jobs'])} заданий за {market['queue_days']} день** ({jobs_share}% от ежедневного пересчёта). Суточный p95 — {market['daily_jobs_p95']}. Astra Batch стоил бы **${f(queue['unique_jobs'] * float(batch['job_usd']), 2)}** за эту очередь и ${f(queue['active'] * float(batch['job_usd']), 2)} за ежедневный пересчёт."""
    choices = [
        strong,
        batch,
        quote("gpt-6.2-sol", "batch"),
        quote("claude-sonnet-5-5", "batch"),
        quote("gemini-3.8-flash", "batch"),
        quote("deepseek-flash", "offpeak"),
        quote("openai/gpt-oss-20b", "standard", "Groq"),
        cheap,
    ]
    blocks["api"] = (
        "Оценка по тарифам без платных вызовов. Суммы в USD.\n\n"
        + table(
            ["Модель и режим", "1 000 заданий", f"{f(market['vacancies'])} вакансий", f"{f(market['open'])} открытых"],
            [
                [
                    row["model"] + " · " + row["mode"] + (" (Groq)" if row["provider"] == "Groq" else ""),
                    f(float(row["job_usd"]) * 1000, 3),
                    f(row["all_vacancies_usd"], 2),
                    f(row["active_usd"], 2),
                ]
                for row in choices
            ],
        )
        + f"\n\nРазбор {corpus['pairs']} сохранённых пакетов оценён в "
        + f"${f(strong['saved_demo_usd'], 3)} на Astra Standard, "
        + f"${f(batch['saved_demo_usd'], 3)} на Astra Batch и "
        + f"${f(cheap['saved_demo_usd'], 5)} на Qwen Flash Batch."
    )

    money = {
        (row["mode"], int(row["horizon_mo"])): row["total_usd"]
        for row in read_csv(OUT / "tco.csv")
        if row["config"] == node_id and float(row["residual_fraction"]) == 0
    }
    payback = {
        row["alternative"]: row
        for row in read_csv(OUT / "payback.csv")
        if row["config"] == node_id
    }
    comparison = payback["batch"]
    blocks["tco"] = (
        f"**{f(comparison['jobs_day'])} заданий в сутки, окно {comparison['window_h']} ч.** "
        f"Qwen3.6-27B Q4 на {comparison['installed_gpus']} RTX 3090. Суммарные расходы в USD при нулевой стоимости перепродажи.\n\n"
        + table(
            ["Месяцы", "Покупка", "Свои свободные GPU", "Аренда", "Astra Batch", "Qwen Flash Batch"],
            [
                [horizon] + [f(money[mode, horizon]) for mode in ("buy", "already_owned", "rent", "batch", "budget")]
                for horizon in config["months"]
            ],
        )
        + "\n\n[Полная таблица TCO](../research/ai_economics/tco.csv)"
    )
    blocks["payback"] = f"""При этой нагрузке простой срок окупаемости покупки относительно Astra Batch — **{f(comparison['payback_mo'], 2)} месяца**, если локальная модель пройдёт проверку качества. Аренда и Qwen Flash Batch стоят в месяц меньше локального OPEX, поэтому окупаемости относительно них при этой нагрузке нет. [Окупаемость по конфигурациям](../research/ai_economics/payback.csv)"""
    mega = {
        int(row["window_h"]): row["gpus"]
        for row in read_csv(OUT / "gpu_capacity.csv")
        if row["config"] == node_id and row["vacancies"] == "1000000" and float(row["update_pct"]) == 100
    }
    speed = next(
        row for row in read_csv(OUT / "throughput_scenarios.csv")
        if row["config"] == node_id and row["queue"] == "all_market" and row["scenario"] == "base"
    )
    blocks["scale"] = f"""Расчётная скорость Qwen3.6-27B на одной RTX 3090 — **{f(speed['jobs_per_hour'])} зад./ч**. Обработка {f(market['vacancies'])} заданий за 8 ч требует {speed['installed_gpus']} GPU, 1 млн за 8 ч — {mega[8]} GPU без резерва. [Варианты моделей](../research/ai_economics/MODELS.md) · [скорости восьми конфигураций](../research/ai_economics/throughput_scenarios.csv) · [парк для разных окон](../research/ai_economics/gpu_capacity.csv)"""
    sensitivity = {
        row["variant"]: row for row in read_csv(OUT / "sensitivity.csv")
    }
    blocks["sensitivity"] = f"""При {f(comparison['jobs_day'])} заданиях в сутки покупка обходится в **${f(sensitivity['база']['buy_month'])}/мес.** за 36 месяцев. Сопровождение втрое дороже поднимает расход до ${f(sensitivity['поддержка ×3']['buy_month'])}, ещё 512 токенов рассуждения — до ${f(sensitivity['рассуждения +512']['buy_month'])}, удвоение цены электричества — до ${f(sensitivity['электричество ×2']['buy_month'])}. Вдвое меньшая скорость требует {f(sensitivity['скорость ×0,5']['gpus'])} GPU. [Сценарии](../research/ai_economics/sensitivity.csv)"""
    cascade = next(
        row for row in read_csv(OUT / "cascade.csv")
        if row["first"] == "budget" and row["second"] == "batch" and row["escalation_pct"] == "10"
    )
    blocks["cascades"] = f"""**Каскад.** Qwen Batch для всех заданий и Astra Batch для {cascade['escalation_pct']}% сложных случаев стоят ${f(cascade['month_usd'])}/мес. при {f(comparison['jobs_day'])} заданиях в сутки. Долю эскалации нужно измерить. Две последовательные Batch-очереди могут занять два окна провайдера. [Расходы каскадов](../research/ai_economics/cascade.csv)"""
    blocks["market"] = f"""Синтетический рынок охватывает {market['companies']} компаний и {f(market['vacancies'])} вакансий. Для оценки длины запроса взяты все {corpus['pairs']} сохранённых вакансий одного работодателя и видимые ответы. Это выборка портфеля. Общерыночная оценка переносит его средние длины на остальные вакансии. [Профиль рынка](../research/ai_economics/market_profile.json)"""

    path = ROOT / "docs/AI_COST_ANALYSIS.md"
    text = path.read_text(encoding="utf8")
    for name, block in blocks.items():
        start, end = f"<!-- begin {name} -->", f"<!-- end {name} -->"
        text, count = re.subn(
            re.escape(start) + r".*?" + re.escape(end),
            lambda _: start + "\n\n" + block + "\n\n" + end,
            text,
            flags=re.S,
        )
        if count != 1:
            raise ValueError(f"Expected one report marker {name}")
    path.write_text(text, encoding="utf8")


if __name__ == "__main__":
    main()
