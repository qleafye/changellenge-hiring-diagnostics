"""Refresh numeric exhibits in the decision report from the default study tables."""
import re

from profile_ai_economics import OUT, ROOT, read_csv, read_json


def f(value, digits=0):
    if value in ("",None):
        return "—"
    return f"{float(value):,.{digits}f}".replace(","," ").replace(".",",")


def table(columns,rows):
    return "\n".join(["| "+" | ".join(columns)+" |","|"+"|".join("---" for c in columns)+"|",
                     *["| "+" | ".join(str(x) for x in row)+" |" for row in rows]])


def main():
    m=read_json(OUT/"market_profile.json")
    t=read_json(OUT/"corpus_hash.json")
    cfg=read_json(OUT/"economics_config.json")
    get=lambda name:list(read_csv(OUT/(name+".csv")))
    prices=get("api_unit_cost")
    def quote(model,mode,provider=None):
        return next(r for r in prices if r["model"]==model and r["mode"]==mode and (provider is None or r["provider"]==provider))
    strong,batch,cheap=[quote(*cfg[k]) for k in ("strong","batch","budget")]
    thresholds=get("break_even"); node_id="qwen27_3090"
    def threshold(alt):
        return next(r for r in thresholds if r["config"]==node_id and r["alternative"]==alt)
    blocks={}
    blocks["decision"]=f"""**При текущей очереди закупка GPU экономически не обоснована.** За 36 месяцев при окне 8 часов покупка узлов с подержанными RTX 3090 и Qwen3.6-27B впервые дешевле Astra Batch при **{f(threshold('batch')['first_jobs_day'])} заданиях в сутки**, а аренды таких же узлов при **{f(threshold('rent')['first_jobs_day'])}**. На расчётной сетке до 1 млн заданий в сутки покупка ни разу не дешевле Qwen Batch. Пороги зависят от качества моделей, тарифов и нагрузки. Кандидат на локальный пилот — одна RTX 3090 с открытым воспроизводимым замером и умеренным CAPEX.

Первичный разбор всех {f(m['vacancies'])} вакансий по среднему размеру {t['pairs']} сохранённых пакетов стоит **${f(strong['all_vacancies_usd'],2)} на GPT-6.2 Astra, ${f(batch['all_vacancies_usd'],2)} на Astra Batch и ${f(cheap['all_vacancies_usd'],2)} на Qwen3.7 Flash Batch Beijing**. Для {t['pairs']} пакетов оценка составляет ${f(strong['saved_demo_usd'],3)}, ${f(batch['saved_demo_usd'],3)} и ${f(cheap['saved_demo_usd'],5)} соответственно. Это расчёт по тарифам без платных вызовов. Доступность пекинского тарифа зависит от региона работодателя."""
    blocks["market"]=f"""В синтетическом рынке {f(m['companies'])} компаний и {f(m['vacancies'])} вакансий. На {m['as_of']} открыты {f(m['open'])}, закрыты наймом {f(m['closed_hired'])}, сняты {f(m['withdrawn'])}. В CSV {f(m['candidates'])} кандидатов, {f(m['nonempty_resumes'])} непустых резюме, {f(m['applications'])} откликов, {f(m['application_events'])} событий и {f(m['feedback'])} отзывов. Оценка рынка основана на средней длине {t['pairs']} демонстрационных пакетов одного работодателя и их видимых ответов. Стратифицированной выборки по работодателям пока нет. [Профиль рынка](../research/ai_economics/market_profile.json)"""
    stats=get("token_statistics")
    selection=[r for r in stats if r["tokenizer"]!="o200k_harmony" and r["part"] in ("production_input","visible")]
    blocks["tokens"]=table(["Токенизатор","Часть","Мин.","Медиана","Среднее","p90","p95 / p99 / макс.","Всего"],[
        [r["tokenizer"],"Вход со схемой" if r["part"]=="production_input" else "Видимый выход",f(r["min"]),f(r["median"],1),f(r["mean"],1),f(r["p90"]),f(r["max"]),f(r["total"])] for r in selection])
    q=m["queue_totals"]
    blocks["queue"]=f"""За {m['queue_days']} день получилось **{f(q['unique_jobs'])} заданий**, или {f(100*q['unique_jobs']/q['active'],2)}% от ежедневного пересчёта ({f(q['active'])} активных вакансий-дней). До объединения совпадений набралось {f(q['published'])} публикаций, {f(q['three_new_reviews'])} запусков по отзывам и {f(q['conversion_band_changed'])} смен диапазона конверсии. Суточный p95 составляет {m['daily_jobs_p95']} заданий. Astra Batch стоил бы около ${f(q['unique_jobs']*float(batch['job_usd']),2)} за эту очередь и ${f(q['active']*float(batch['job_usd']),2)} за ежедневный пересчёт. [Временной ряд](../research/ai_economics/historical_queue.csv) · [сравнение режимов](../research/ai_economics/workload_policies.csv)"""
    choices=[strong,batch,quote("gpt-6.2-sol","batch"),quote("gpt-6-luna","batch"),quote("claude-opus-5-5","batch"),
             quote("claude-sonnet-5-5","batch"),quote("claude-haiku-5-5","batch"),quote("gemini-3.1-pro-preview","batch"),
             quote("gemini-3.8-flash","batch"),quote("gemini-3.5-flash-lite","batch"),quote("deepseek-flash","offpeak"),
             quote("deepseek-v4-pro","offpeak"),cheap,quote("openai/gpt-oss-20b","standard","Groq")]
    blocks["api"]=table(["Поставщик","Модель и режим","USD / 1 000 заданий","USD / 6 000 вакансий","USD / 1 846 открытых"],[
        [r["provider"],r["model"]+" · "+r["mode"],f(float(r["job_usd"])*1000,3),f(r["all_vacancies_usd"],2),f(r["active_usd"],2)] for r in choices])
    demand=next(r for r in get("api_capacity") if r["provider"]=="Groq" and r["active_vacancies"]=="1000000" and r["update_pct"]=="100" and r["window_h"]=="8")
    blocks["api_capacity"]=f"""Для 1 млн заданий за 8 часов Groq gpt-oss-20b требует около **{f(demand['required_rpm'])} запросов и {f(float(demand['required_total_tpm'])/1e6,2)} млн токенов в минуту** с учётом повторов. Developer Tier ограничен 1 000 RPM и 250 000 TPM, поэтому нужна повышенная квота. В OpenAI Batch 1,03 млн попыток потребуют минимум 21 файл при лимите 50 000 запросов на файл. Лимиты 200 МБ и токенов в очереди могут потребовать меньших файлов и нескольких волн. [Groq Models](https://console.groq.com/docs/models) · [OpenAI Batch limits](https://developers.openai.com/api/docs/guides/batch) · [квоты по окнам](../research/ai_economics/api_capacity.csv)"""
    speeds=[r for r in get("throughput_scenarios") if r["queue"]=="all_market" and r["scenario"]=="base"]
    inputs={r["config"]:r for r in get("inference_assumptions")}
    blocks["speed"]=table(["Модель / узел","Параллельные запросы/узел","Вход / выход, ток./с","Заданий/ч на узел","GPU на 6 000 за 8 ч","Время, ч"],[
        [r["config"],inputs[r["config"]]["concurrency"],f(r["prefill_tps"])+" / "+f(r["decode_tps"]),f(r["jobs_per_hour"]),r["installed_gpus"],f(r["elapsed_hours"],1)] for r in speeds])
    caps=get("gpu_capacity")
    mega={int(r['window_h']):r['gpus'] for r in caps if r["config"]==node_id and r["vacancies"]=="1000000" and float(r["update_pct"])==100}
    blocks["scale"]=f"""Для 1 млн заданий Qwen 27B на базовой скорости требует **{mega[4]} / {mega[8]} / {mega[12]} / {mega[24]} RTX 3090** при окнах **4 / 8 / 12 / 24 ч**, без запаса. При 5% изменений очередь сокращается до 50 000 заданий в день. Расчёт охватывает 10, 50, 100, 500 тысяч и 1 млн активных вакансий с долями обновлений 1, 5, 10, 25 и 100%. [Требуемый парк](../research/ai_economics/gpu_capacity.csv) · [месячные расходы](../research/ai_economics/cost_scenarios.csv) · [три сценария скорости](../research/ai_economics/throughput_scenarios.csv)"""
    rows=get("tco")
    money={(r["mode"],int(r["horizon_mo"])):r["total_usd"] for r in rows if r["config"]==node_id and float(r["residual_fraction"])==0}
    blocks["tco"]="**100 000 активных вакансий, 5% обновлений в сутки, Qwen 27B Q4 / RTX 3090.** Накопленные денежные расходы в USD при нулевой выручке от продажи оборудования.\n\n"+table(["Горизонт","Покупка","Свободный парк уже есть","Аренда","Astra Batch","Qwen Flash Batch"],[[h]+[f(money[k,h]) for k in ("buy","already_owned","rent","batch","budget")] for h in cfg["months"]])+"\n\n[Полная таблица TCO](../research/ai_economics/tco.csv)"
    cascade=get("cascade")
    alternatives=list(dict.fromkeys((r["first"],r["second"]) for r in cascade))
    blocks["cascades"]=table(["Каскад","5%, USD/мес.","10%","20%","30%","Экономия при 10% против сильной модели"],[
        [low+" → "+high]+[f(next(r["month_usd"] for r in cascade if r["first"]==low and r["second"]==high and int(r["escalation_pct"])==p),0) for p in cfg["escalation_percentages"]]+
        [f(next(r["saving_pct"] for r in cascade if r["first"]==low and r["second"]==high and r["escalation_pct"]=="10"),1)+"%"] for low,high in alternatives])
    sens={r["variant"]:r for r in get("sensitivity")}
    blocks["sensitivity"]=f"""При 5 000 заданиях в сутки покупка парка RTX 3090 обходится в среднем в **${f(sens['база']['buy_month'])}/мес.** за 36 месяцев. Расход вырастает до ${f(sens['поддержка ×3']['buy_month'])} при тройной цене сопровождения, до ${f(sens['рассуждения +512']['buy_month'])} при 512 дополнительных токенах рассуждения и до ${f(sens['электричество ×2']['buy_month'])} при удвоении цены электричества. При падении скорости вдвое нужны {f(sens['скорость ×0,5']['gpus'])} GPU. При снижении тарифа Astra Batch вдвое он стоит ${f(sens['API −50%']['batch_month'])}/мес. [Однофакторные сценарии](../research/ai_economics/sensitivity.csv)"""
    path=ROOT/"docs/AI_COST_ANALYSIS.md"
    text=path.read_text(encoding="utf8")
    for name,block in blocks.items():
        start,end=f"<!-- begin {name} -->",f"<!-- end {name} -->"
        text,n=re.subn(re.escape(start)+r".*?"+re.escape(end),lambda _:start+"\n\n"+block+"\n\n"+end,text,flags=re.S)
        if n!=1: raise ValueError(f"Expected one report marker {name}")
    path.write_text(text,encoding="utf8")


if __name__=="__main__":
    main()
