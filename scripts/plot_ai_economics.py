"""Render the published tables as eleven exportable decision charts."""
import argparse
import csv
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from profile_ai_economics import OUT

RED, BLACK, BLUE, GREEN, GREY = "#BD0C1E", "#121217", "#1058C3", "#257461", "#626262"
DISPLAY = {"strong":"Astra API","batch":"Astra Batch","budget":"Qwen Flash Batch",
           "qwen8_3090":"Qwen 8B · 3090","qwen27_3090":"Qwen 27B · 3090","oss20_4090":"gpt-oss 20B · 4090",
           "oss120_pro":"gpt-oss 120B · PRO 6000","qwen27_l40s":"Qwen 27B · L40S","rent":"Аренда","buy":"Покупка",
           "qwen27_2x3090":"Qwen 27B · 2×3090","oss20_5090":"gpt-oss 20B · 5090",
           "qwen122_2xpro":"Qwen 122B · 2×PRO 6000","api_cascade_10pct":"API-каскад 10%"}


def table(root,name):
    with (root/(name+".csv")).open(encoding="utf-8-sig",newline="") as file:
        return list(csv.DictReader(file))


def num(x):
    return float(x) if x not in ("",None) else np.nan


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dir",type=Path,default=OUT)
    args=parser.parse_args()
    folder=args.dir/"charts"
    folder.mkdir(parents=True,exist_ok=True)
    plt.rcParams.update({"font.family":"DejaVu Sans","font.size":10,"axes.spines.top":False,"axes.spines.right":False,
                         "axes.spines.left":False,"axes.spines.bottom":False,"axes.axisbelow":True,"axes.titlecolor":BLACK,
                         "axes.labelcolor":GREY,"xtick.color":GREY,"ytick.color":BLACK,"svg.fonttype":"none","svg.hashsalt":"changellenge-econ"})
    def canvas(title,subtitle):
        fig,ax=plt.subplots(figsize=(9.6,5))
        fig.subplots_adjust(left=.27,right=.96,top=.81,bottom=.17)
        fig.text(.035,.95,title,weight="bold",size=16,color=BLACK,va="top")
        fig.text(.035,.875,subtitle,size=9.5,color=GREY,va="top")
        ax.grid(axis="x",color="#E7E7E7")
        ax.tick_params(axis="both",length=0,pad=5)
        return fig,ax
    def save(fig,name,note):
        fig.text(.035,.026,note,size=8,color=GREY)
        fig.savefig(folder/(name+".svg"),metadata={"Date":None},facecolor="white")
        plt.close(fig)
    def lines(ax):
        ax.grid(False)
        ax.grid(axis="y",color="#E7E7E7")
        ax.legend(frameon=False,fontsize=8,loc="best")
    def lab(key):
        return DISPLAY.get(key,key)

    apis=table(args.dir,"api_unit_cost")
    targets=[("OpenAI","gpt-6.2-astra","standard"),("OpenAI","gpt-6.2-astra","batch"),("Anthropic","claude-sonnet-5-5","standard"),
             ("Google","gemini-3.8-flash","batch"),("DeepSeek","deepseek-flash","offpeak"),("Groq","openai/gpt-oss-20b","standard"),
             ("OpenAI","gpt-6-luna","batch"),("Alibaba","qwen3.7-flash","batch")]
    chosen=[next(r for r in apis if (r["provider"],r["model"],r["mode"])==target) for target in targets]
    fig,ax=canvas("Сколько стоит первичный разбор 6 000 вакансий","Объём одного запроса оценён по фактическим пакетам 18 демо-вакансий.")
    labels=[r["model"].replace("openai/","")+" · "+r["mode"] for r in chosen]
    vals=[num(r["all_vacancies_usd"]) for r in chosen]
    ax.barh(labels,vals,color=[RED]+[GREY]*7); ax.invert_yaxis(); ax.set_xscale("log"); ax.set_xlabel("USD за весь рынок · логарифмическая шкала")
    save(fig,"01-market-api","Кэш-хиты 0%. Условия региона и результаты контроля качества проверяются отдельно.")

    scen=table(args.dir,"cost_scenarios"); pay=table(args.dir,"payback"); threshold=table(args.dir,"break_even")
    first=pay[0]; nday=int(first["jobs_day"]); pick=[r for r in scen if int(r["jobs_day"])==nday and int(r["vacancies"])==100000]
    if not pick: pick=[r for r in scen if int(r["jobs_day"])==nday]
    chosen=[r for r in pick if r["mode"]=="api" or r["architecture"] in ("qwen27_3090","oss120_pro")]
    fig,ax=canvas("Стоимость одной принятой рекомендации",f"Рабочая очередь {nday:,} вакансий/сутки. Экспертная приёмка — сценарное допущение.")
    values=sorted({lab(r["architecture"])+(f" · {lab(r['mode'])}" if r["mode"]!="api" else ""):num(r["per_accepted_usd"]) for r in chosen}.items(),key=lambda x:x[1])
    ax.barh([k for k,v in values],[v for k,v in values],color=[BLUE if "·" in k else RED for k,v in values]); ax.invert_yaxis();ax.set_xscale("log");ax.set_xlabel("USD / принятая карточка · логарифмическая шкала")
    save(fig,"02-unit","В свою машину включены полная смета узла, сопровождение, электричество и ремонт.")

    fig,ax=canvas("Месячный бюджет при 5% обновлений", "Рост числа активных вакансий требует новых узлов, когда исчерпано суточное окно.")
    for arch,mode,color in [("batch","api",RED),("budget","api",BLACK),("qwen27_3090","rent",BLUE),("qwen27_3090","buy",GREEN)]:
        data=[r for r in scen if float(r["update_pct"])==5 and r["architecture"]==arch and r["mode"]==mode]
        data.sort(key=lambda r:int(r["vacancies"]))
        ax.plot([int(r["vacancies"]) for r in data],[num(r["month_usd"]) for r in data],"-o",color=color,label=lab(arch)+(f" · {lab(mode)}" if mode!="api" else ""),ms=4)
    ax.set_xscale("log");ax.set_yscale("log");ax.set_xlabel("Активные вакансии");ax.set_ylabel("USD / месяц");lines(ax)
    save(fig,"03-scale","Обе оси логарифмические. Полное покрытие региона и проходимость проверки качества пока неизвестны.")

    tco=table(args.dir,"tco")
    fig,ax=canvas("Денежные расходы за срок эксплуатации",f"{nday:,} заданий в сутки, Qwen 27B на RTX 3090. Остаточная стоимость в этом сравнении равна нулю.")
    for mode,color in [("buy",RED),("already_owned",BLACK),("rent",BLUE),("batch",GREEN),("budget",GREY)]:
        data=[r for r in tco if r["config"]=="qwen27_3090" and r["mode"]==mode and float(r["residual_fraction"])==0]
        data.sort(key=lambda r:int(r["horizon_mo"]));ax.plot([num(r["horizon_mo"]) for r in data],[num(r["total_usd"]) for r in data],"-o",color=color,label="Узел уже куплен" if mode=="already_owned" else lab(mode),ms=4)
    ax.set_yscale("log");ax.set_xlabel("Месяцы");ax.set_ylabel("Накопленные USD · лог. шкала");lines(ax)
    save(fig,"04-tco","Сценарий имеющегося узла предполагает достаточную свободную мощность всего показанного парка.")

    fig,ax=canvas("Окупится ли покупка за пять лет?",f"{nday:,} заданий в сутки. Число месяцев до возврата вложений при одинаковой нагрузке.")
    configs=list(dict.fromkeys(r["config"] for r in pay))
    for i,alternative in enumerate(["batch","budget","rent"]):
        vals=[num(next(r["payback_mo"] for r in pay if r["config"]==c and r["alternative"]==alternative)) for c in configs]
        for j,v in enumerate(vals):
            if np.isnan(v) or v>60:
                ax.scatter(62,j+(i-1)*.21,marker="x",s=21,color=[RED,GREY,BLUE][i])
            else:ax.scatter(v,j+(i-1)*.21,color=[RED,GREY,BLUE][i],s=29)
        ax.scatter([],[],color=[RED,GREY,BLUE][i],label=lab(alternative))
    ax.set_yticks(range(len(configs)),[lab(c) for c in configs]);ax.set_xlim(0,66);ax.set_xlabel("Месяцы · × справа означает отсутствие окупаемости за 60 месяцев");ax.legend(frameon=False,fontsize=8)
    save(fig,"05-payback","Расчёт от экономии текущих расходов. Альтернативы должны отдельно пройти проверку качества.")

    fig,ax=canvas("Минимальная очередь для покупки узлов","Первый объём, при котором денежные расходы на покупку с эксплуатацией ниже альтернативы.")
    for i,alt in enumerate(["batch","budget","rent"]):
        y=[num(next(r["first_jobs_day"] for r in threshold if r["config"]==c and r["alternative"]==alt)) for c in configs]
        ax.scatter(y,np.arange(len(configs))+(i-1)*.20,color=[RED,GREY,BLUE][i],s=28,label=lab(alt))
    ax.set_yticks(range(len(configs)),[lab(c) for c in configs]);ax.set_xscale("log");ax.set_xlabel("Заданий в сутки · логарифмическая шкала");ax.legend(frameon=False,fontsize=8)
    save(fig,"06-break-even","Отсутствие точки означает, что порог не найден до 1 млн заданий в сутки.")

    fig,ax=canvas("Аренда и покупка для совместимых пар",f"USD в месяц при {nday:,} заданиях/сутки. Квантизация и движок зафиксированы в исходной таблице.")
    ref={r["config"]:r for r in pay if r["alternative"]=="rent"}
    for i,k in enumerate(["alternative_usd_mo","local_opex_mo"]):
        vals=[num(ref[c][k])+(num(ref[c]["capex"])/36 if i else 0) for c in configs]
        ax.barh(np.arange(len(configs))+(i-.5)*.33,vals,height=.3,color=[BLUE,RED][i],label=["Аренда","Покупка на 36 мес."][i])
    ax.set_yticks(range(len(configs)),[lab(c) for c in configs]);ax.set_xlabel("USD / месяц");ax.legend(frameon=False,fontsize=8)
    save(fig,"07-local-models","Скорость — плановое значение для данной пары, не универсальная производительность GPU.")

    caps=table(args.dir,"gpu_capacity")
    fig,ax=canvas("Сколько GPU требуется на суточную очередь","Qwen 27B на RTX 3090, базовая скорость. Короткое окно требует больше параллельных копий.")
    for hours,color in [(4,RED),(8,BLUE),(12,GREEN),(24,BLACK)]:
        pts=sorted({(int(r["jobs_day"]),int(r["gpus"])) for r in caps if r["config"]=="qwen27_3090" and num(r["window_h"])==hours and int(r["jobs_day"])>0})
        ax.scatter([x for x,y in pts],[y for x,y in pts],color=color,label=f"{hours} ч",s=13,alpha=.80)
    ax.set_xscale("log");ax.set_yscale("log");ax.set_xlabel("Заданий в сутки");ax.set_ylabel("Установлено GPU");lines(ax)
    save(fig,"08-gpus","Маркеры показывают только рассчитанные объёмы. Для промежуточной очереди используйте калькулятор.")

    hist=table(args.dir,"historical_queue")
    fig,ax=canvas("Повторный разбор только при значимом изменении","Историческое воспроизведение двух правил и регистрации новой вакансии. Один запуск в сутки.")
    indexes=np.arange(len(hist));ax.fill_between(indexes,[num(r["active"]) for r in hist],color="#E7E7E7",label="Все активные ежедневно")
    ax.plot(indexes,[num(r["unique_jobs"]) for r in hist],color=RED,label="Очередь после объединения")
    marks=np.linspace(0,len(hist)-1,6).astype(int);ax.set_xticks(marks,[hist[m]["date"][5:] for m in marks]);ax.set_xlabel("Дата синтетического рынка · месяц-день");ax.set_ylabel("Заданий в сутки");lines(ax)
    save(fig,"09-incremental","Изменения текста и исторические версии всей диагностики не зарегистрированы.")

    cascade=table(args.dir,"cascade")
    fig,ax=canvas("Экономика второй проверки сильной моделью","100% запросов проходят первую модель. Эскалированное задание оплачивается в обоих звеньях.")
    for (low,high),color in zip(dict.fromkeys((r["first"],r["second"]) for r in cascade),[RED,BLUE,GREEN,BLACK]):
        pts=[r for r in cascade if (r["first"],r["second"])==(low,high)]
        ax.plot([num(r["escalation_pct"]) for r in pts],[num(r["month_usd"]) for r in pts],"-o",label=f"{lab(low)} → {lab(high)}",color=color,ms=4)
    ax.set_xlabel("Доля передачи на вторую модель, %");ax.set_ylabel("USD / месяц");lines(ax)
    save(fig,"10-cascade","Предполагаемые доли эскалации требуют измерения в слепом продуктовом тесте.")

    sens=table(args.dir,"sensitivity");base=sens[0]
    fig,ax=canvas("Что меняет бюджет покупки сильнее всего","Изменён один параметр за раз. Qwen 27B на RTX 3090, средняя месячная стоимость владения.")
    ranked=sorted([(r["variant"],100*(num(r["buy_month"])/num(base["buy_month"])-1)) for r in sens[1:]],key=lambda kv:abs(kv[1]),reverse=True)[:8]
    ax.barh([x for x,y in ranked],[y for x,y in ranked],color=[RED if y>0 else BLUE for x,y in ranked]);ax.axvline(0,color=BLACK,lw=.7);ax.invert_yaxis();ax.set_xlabel("Изменение месячного бюджета, %")
    save(fig,"11-sensitivity","Эффект может быть ступенчатым, когда скорость или объём выводит очередь за вместимость узла.")


if __name__=="__main__":
    main()
