"""Reproduce the HR inference study or price a different workload, without API calls."""
import argparse
import csv
import json
from dataclasses import replace
from math import ceil, floor, isfinite
from pathlib import Path
from statistics import mean

from ai_economics_model import Node, Tokens, api_attempt, cash_tco, fleet, payback
from profile_ai_economics import OUT, ROOT, measure, read_csv, read_json, source_digest, write_csv


def number(value):
    return round(value, 8) if isinstance(value,float) else value


def dump(directory, name, records):
    if not records:
        return
    write_csv(directory / (name+".csv"), [{key:number(value) for key,value in record.items()} for record in records])


def nodes(rows, args):
    machines = []
    for r in rows:
        prices = [float(r[key]) for key in ("gpu_usd","cpu_ram_mainboard_usd","storage_usd","psu_cooling_case_usd","shipping_setup_link_usd")]
        n = Node(r["config"],r["model"],r["tokenizer"],int(r["gpus_node"]),sum(prices),
                 float(r["load_kw"]),float(r["idle_kw"]),float(r["startup_h"]),float(r["weights_volume_gb"]),
                 float(r["rent_usd_gpu_h"]),float(r["prefill_tps"]),float(r["decode_tps"]),float(r["reasoning_tokens"]))
        if args.capex is not None:
            n = replace(n,capex=args.capex)
        if args.rent_usd_gpu_h is not None:
            n = replace(n,rent_gpu_h=args.rent_usd_gpu_h)
        if args.prefill_tps is not None:
            n = replace(n,prefill=args.prefill_tps)
        if args.decode_tps is not None:
            n = replace(n,decode=args.decode_tps)
        machines.append(n)
    return machines


def workloads(args):
    paths = [ROOT/"ai/prompt.md",ROOT/"ai/inputs.json",ROOT/"public/insights.json",OUT/"output_schema.json"]
    metadata = read_json(OUT/"corpus_hash.json")
    if metadata["sources_lf_sha256"] != source_digest(paths):
        raise ValueError("AI inputs/outputs changed. Run profile_ai_economics.py with the local tokenizers.")
    groups = {}
    for r in read_csv(OUT/"token_counts.csv"):
        groups.setdefault(r["tokenizer"],[]).append(r)
    result = {}
    for name,rows in groups.items():
        total = mean(int(r["production_input"]) for r in rows)
        visible = mean(int(r["visible"]) for r in rows)
        result[name] = Tokens(total if args.input_tokens is None else args.input_tokens,
                              (visible if args.visible_tokens is None else args.visible_tokens)+args.extra_output_tokens,0)
    return result


def api_rows(args, cfg, groups, data):
    result = []
    cache_target_seen = False
    for r in read_csv(args.prices):
        if r["input_usd_m"] == "" or r["output_usd_m"] == "":
            continue
        name,mode,provider = r["model"],r["mode"],r["provider"]
        encoding = "Qwen3.6-27B-FP8" if name.startswith("qwen") else ("o200k_harmony" if "gpt-oss" in name else "o200k_base")
        no_reason = ((name.startswith("qwen3.7-flash") or name.startswith("qwen-plus")) and mode != "thinking")
        reason = cfg["budget_reasoning"] if no_reason else cfg["reasoning_tokens"]
        work = replace(groups[encoding],reasoning=reason)
        # The bundled cross-provider quotes were collected for short inputs. A custom
        # price sheet can declare its verified interval and context for every row.
        cap = int(r.get("max_input_at_price") or 32000)
        if work.input > cap or (r["context_tokens"] and work.input + work.output > int(r["context_tokens"])):
            raise ValueError(f"{provider} {name} {mode}: the supplied tariff/context does not cover this length. "
                             "Supply a verified price CSV with max_input_at_price for all rows.")
        cache_price = float(r["cached_usd_m"]) if r["cached_usd_m"] else None
        is_target = [provider, name, mode] == args.cache_target
        if is_target:
            cache_target_seen = True
        eligible_cached = cfg["cached_tokens"] if is_target else 0
        written = args.cache_write_tokens if is_target else 0
        if is_target and cache_price is None and (eligible_cached or written):
            raise ValueError(f"{provider} {name} {mode}: this snapshot contains no verified cache rates for this mode")
        if written and (provider not in ("OpenAI", "Anthropic") or mode != "standard"):
            raise ValueError("The study models explicit paid cache writes only for a selected standard OpenAI/Anthropic endpoint.")

        ri = float(r["input_usd_m"]) if args.input_price is None else args.input_price
        ro = float(r["output_usd_m"]) if args.output_price is None else args.output_price
        price = api_attempt(work,ri,ro,cache_price,eligible_cached,written,args.cache_write_price)
        unit = price*(1+cfg["retry_fraction"])
        result.append(dict(provider=provider,model=name,mode=mode,region=r["region"],token_counter=encoding,
                           input_tokens=work.input,visible_tokens=work.visible,reasoning_assumed=work.reasoning,
                           cached_tokens=eligible_cached,written_tokens=written,attempt_usd=price,job_usd=unit,per_accepted_usd=unit/cfg["accepted_fraction"],
                           saved_demo_usd=unit*data["demo"],all_vacancies_usd=unit*data["vacancies"],
                           active_usd=unit*data["open"]))
    if args.cache_target and not cache_target_seen:
        raise ValueError("Cache target is absent from the rate sheet")
    return result


def as_months(f, months, cfg, residual):
    life = cfg["lifetime_months"]
    purchases = ceil(months/life)
    # Optional salvage on replacement as well as disposal at the horizon.
    return cash_tco(f["capex"]*purchases,f["own_opex_month"],months,residual)


def grid(args, cfg, data, rates, machines, groups):
    volumes = sorted(set([data["open"],*cfg["tiers"],args.vacancies]))
    rows,capacity = [],[]
    for n in volumes:
        for pct in sorted(set(cfg["update_percentages"] + [args.changed_percent])):
            jobs = ceil(n*pct/100)
            for key,unit in rates.items():
                month = jobs*30*unit+cfg["api_ops_usd_mo"]
                rows.append(dict(vacancies=n,update_pct=pct,jobs_day=jobs,architecture=key,mode="api",window_h=24,
                                 gpu_count=0,month_usd=month,per_accepted_usd=month/(jobs*30*cfg["accepted_fraction"]) if jobs else None))
            for node in machines:
                w = replace(groups[node.tokenizer],reasoning=args.reasoning_tokens if args.reasoning_tokens is not None else node.reasoning)
                for window in sorted(set(cfg["window_hours"]+[args.window_hours])):
                    f = fleet(node,w,jobs,window,cfg,args.throughput_multiplier)
                    capacity.append(dict(vacancies=n,update_pct=pct,jobs_day=jobs,config=node.id,window_h=window,
                                         **{k:f[k] for k in ("gpus","nodes","gpu_hours","elapsed_h","rent_h")}))
                    if window == args.window_hours:
                        for mode,monthly in [("rent",f["rent_month"]),("buy",as_months(f,args.months,cfg,0)/args.months)]:
                            rows.append(dict(vacancies=n,update_pct=pct,jobs_day=jobs,architecture=node.id,mode=mode,
                                             window_h=window,gpu_count=f["running_gpus"] if mode=="rent" else f["gpus"],month_usd=monthly,
                                             per_accepted_usd=monthly/(jobs*30*cfg["accepted_fraction"]) if jobs else None))
    return rows,capacity


def tco_and_crossover(args,cfg,rates,machines,groups):
    jobs = ceil(args.vacancies*args.changed_percent/100)
    tcos, recoveries, crossovers = [], [], []
    alternatives = dict(rates, api_cascade_10pct=rates["budget"]+rates["batch"]*.1)
    for node in machines:
        w = replace(groups[node.tokenizer],reasoning=args.reasoning_tokens if args.reasoning_tokens is not None else node.reasoning)
        def quote(n):
            return fleet(node,w,n,args.window_hours,cfg,args.throughput_multiplier)
        f=quote(jobs)
        for h in sorted(set([*cfg["months"],args.months])):
            for res in sorted(set([0,cfg["residual_fraction"]])):
                for mode, amount in [("buy",as_months(f,h,cfg,res)),("already_owned",as_months(f,h,cfg,res)-f["capex"]*(1-res)),
                                    ("rent",f["rent_month"]*h), *[(k,(v*jobs*30+cfg["api_ops_usd_mo"])*h) for k,v in alternatives.items()]]:
                    tcos.append(dict(config=node.id,mode=mode,jobs_day=jobs,gpus=f["running_gpus"] if mode=="rent" else (f["gpus"] if mode in ("buy","already_owned") else 0),
                                     horizon_mo=h,residual_fraction=res,total_usd=amount))
        for alt in [*alternatives,"rent"]:
            alt_month = f["rent_month"] if alt=="rent" else jobs*30*alternatives[alt]+cfg["api_ops_usd_mo"]
            months = payback(f["capex"],f["own_opex_month"],alt_month)
            if jobs == 0:
                months = None
            recoveries.append(dict(config=node.id,alternative=alt,jobs_day=jobs,window_h=args.window_hours,
                                   installed_gpus=f["gpus"],capex=f["capex"],local_opex_mo=f["own_opex_month"],
                                   alternative_usd_mo=alt_month,payback_mo=months,within_design_life=months is not None and months<=cfg["lifetime_months"],
                                   saving_36mo=alt_month*36-as_months(f,36,cfg,0),saving_60mo=alt_month*60-as_months(f,60,cfg,0)))
            # Search each capacity step separately: total costs can jump with the next node.
            seconds = (w.input/node.prefill+w.output/node.decode)/args.throughput_multiplier
            slots = floor((args.window_hours-node.startup_h)*3600/seconds)
            def margin(n):
                state=quote(n)
                alternative=state["rent_month"] if alt=="rent" else n*30*alternatives[alt]+cfg["api_ops_usd_mo"]
                return alternative*args.months-as_months(state,args.months,cfg,0)
            limit = max(1_000_000,jobs)
            lower, boundary, threshold = 1,1,None
            while lower<=limit:
                upper=min(limit,floor(boundary*slots/(1+cfg["retry_fraction"])))
                if upper>=lower and margin(upper)>=0:
                    lo,hi=lower,upper
                    while lo<hi:
                        middle=(lo+hi)//2
                        if margin(middle)>=0: hi=middle
                        else: lo=middle+1
                    threshold=lo
                    break
                lower=upper+1
                boundary+=1
            crossovers.append(dict(config=node.id,alternative=alt,window_h=args.window_hours,horizon_mo=args.months,
                                   first_jobs_day=threshold,active_vacancies_at_configured_change_pct=floor((threshold-1)*100/args.changed_percent)+1 if threshold and args.changed_percent else None,
                                   model_tokens_per_day=threshold*(w.input+w.output)*(1+cfg["retry_fraction"]) if threshold else None,
                                   installed_gpus=quote(threshold)["gpus"] if threshold else None,search_max_jobs_day=limit))
    return tcos,recoveries,crossovers


def cascades(args,cfg,rates,machines,groups):
    by_id = {n.id:n for n in machines}
    daily = ceil(args.vacancies*args.changed_percent/100)
    records = []
    def price(name,jobs,window):
        if name in rates:
            return jobs*30*rates[name],0
        node = by_id[name]
        w = replace(groups[node.tokenizer],reasoning=args.reasoning_tokens if args.reasoning_tokens is not None else node.reasoning)
        f = fleet(node,w,jobs,window,cfg,args.throughput_multiplier)
        return f["rent_month"],f["running_gpus"]
    for low,high in (("budget","batch"),("qwen8_3090","batch"),("oss20_4090","oss120_pro"),("qwen8_3090","qwen27_3090")):
        if any(key not in rates and key not in by_id for key in (low,high)):
            continue
        both_local = low not in rates and high not in rates
        stage_window = args.window_hours / 2 if both_local else args.window_hours
        base,ng = price(low,daily,stage_window)
        baseline,_ = price(high,daily,args.window_hours)
        for pct in cfg["escalation_percentages"]:
            escalated=ceil(daily*pct/100)
            extra,strong_gpus=price(high,escalated,stage_window)
            # Shared operations engineer handles the two rented pools once.
            shared = cfg["rent_engineer_usd_mo"] if ng and strong_gpus else 0
            monthly=base+extra-shared
            records.append(dict(first=low,second=high,jobs_day=daily,escalation_pct=pct,second_jobs_day=escalated,
                                first_gpus=ng,second_gpus=strong_gpus,local_stage_window_h=stage_window,month_usd=monthly,strong_only_month=baseline,
                                saving_pct=(1-monthly/baseline)*100 if baseline else None))
    return records


def sensitivity(args,cfg,rates,machines,groups):
    n=next((x for x in machines if x.id=="qwen27_3090"),machines[0])
    base=groups[n.tokenizer]
    jobs=ceil(args.vacancies*args.changed_percent/100)
    rows=[]
    variants=[
        ("база",1,1,1,1,1,0,1,1,1,1,1,0),
        ("API −50%",.5,1,1,1,1,0,1,1,1,1,1,0),("API +50%",1.5,1,1,1,1,0,1,1,1,1,1,0),
        ("узел −30%",1,.7,1,1,1,0,1,1,1,1,1,0),("узел +30%",1,1.3,1,1,1,0,1,1,1,1,1,0),
        ("электричество ×2",1,1,2,1,1,0,1,1,1,1,1,0),("электричество ×0,5",1,1,.5,1,1,0,1,1,1,1,1,0),
        ("вход ×2",1,1,1,2,1,0,1,1,1,1,1,0),("рассуждения +512",1,1,1,1,1,512,1,1,1,1,1,0),
        ("очередь ×2",1,1,1,1,2,0,1,1,1,1,1,0),("обновления ×0,2",1,1,1,1,.2,0,1,1,1,1,1,0),
        ("скорость ×0,5",1,1,1,1,1,0,.5,1,1,1,1,0),("скорость ×1,5",1,1,1,1,1,0,1.5,1,1,1,1,0),
        ("поддержка ×3",1,1,1,1,1,0,1,3,1,1,1,0),("горизонт 12 мес.",1,1,1,1,1,0,1,1,12/args.months,1,1,0),
        ("остаток 25%",1,1,1,1,1,0,1,1,1,1,1,.25),("дополнительные повторы",1,1,1,1,1,0,1,1,1,1.15,1,0),
        ("резерв 10% узлов",1,1,1,1,1,0,1,1,1,1,1.1,0)]
    for label,api,cap,power,prompt,load,reason,speed,labor,horizon,retry,backup,res in variants:
        c=dict(cfg,electricity_usd_kwh=cfg["electricity_usd_kwh"]*power,own_engineer_usd_mo=cfg["own_engineer_usd_mo"]*labor,
               rent_engineer_usd_mo=cfg["rent_engineer_usd_mo"]*labor,retry_fraction=(1+cfg["retry_fraction"])*retry-1,
               backup_fraction=round(backup-1,3)+cfg["backup_fraction"])
        tokens=replace(base,input=base.input*prompt,reasoning=(args.reasoning_tokens if args.reasoning_tokens is not None else n.reasoning)+reason)
        daily=ceil(jobs*load)
        f=fleet(replace(n,capex=n.capex*cap),tokens,daily,args.window_hours,c,args.throughput_multiplier*speed)
        h=round(args.months*horizon)
        a = next(x for x in args.api_results if [x["model"],x["mode"]]==cfg["batch"])
        quote = next(x for x in read_csv(args.prices) if [x["model"],x["mode"]]==cfg["batch"])
        ri=float(quote["input_usd_m"]) if args.input_price is None else args.input_price
        ro=float(quote["output_usd_m"]) if args.output_price is None else args.output_price
        at = Tokens(a["input_tokens"]*prompt,a["visible_tokens"],a["reasoning_assumed"]+reason)
        api_unit=api_attempt(at,ri,ro,float(quote["cached_usd_m"]) if quote["cached_usd_m"] else None,a["cached_tokens"],a["written_tokens"],args.cache_write_price)*api
        api_month=daily*30*(1+c["retry_fraction"])*api_unit+cfg["api_ops_usd_mo"]
        rows.append(dict(variant=label,config=n.id,jobs_day=daily,gpus=f["gpus"],buy_month=as_months(f,h,c,res)/h,
                         rent_month=f["rent_month"],batch_month=api_month))
    return rows


def parse():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--config",type=Path,default=OUT/"economics_config.json")
    p.add_argument("--prices",type=Path,default=OUT/"api_pricing.csv")
    p.add_argument("--cache-target",nargs=3,metavar=("PROVIDER","MODEL","MODE"),help="one endpoint for measured cache allocations")
    p.add_argument("--nodes",type=Path,default=OUT/"inference_assumptions.csv")
    p.add_argument("--out",type=Path,help="write all CSV tables")
    p.add_argument("--qwen-tokenizer",type=Path,help="retokenize the saved corpus before calculating")
    p.add_argument("--vacancies",type=int,default=100000)
    for name in ("changed-percent","throughput-multiplier","electricity-price","input-tokens","visible-tokens","reasoning-tokens","extra-output-tokens",
                 "input-price","output-price","capex","rent-usd-gpu-h","prefill-tps","decode-tps","monthly-maintenance-pct","own-labor","rent-labor",
                 "residual-pct","retry-pct","success-pct","window-hours","cached-tokens","cache-write-tokens","cache-write-price"):
        p.add_argument("--"+name,type=float)
    p.add_argument("--months",type=int)
    p.add_argument("--lifetime-months",type=int)
    args=p.parse_args()
    cfg=read_json(args.config)
    for name,value in vars(args).items():
        if isinstance(value,(float,int)) and (not isfinite(value) or value<0):
            p.error(f"{name} must be finite and nonnegative")
    updates={"electricity_price":"electricity_usd_kwh","own_labor":"own_engineer_usd_mo","rent_labor":"rent_engineer_usd_mo",
             "reasoning_tokens":"reasoning_tokens","lifetime_months":"lifetime_months","cached_tokens":"cached_tokens"}
    for name,key in updates.items():
        if getattr(args,name) is not None:
            cfg[key]=getattr(args,name)
    if args.reasoning_tokens is not None:
        cfg["budget_reasoning"]=args.reasoning_tokens
    for name,key,scale in [("residual_pct","residual_fraction",.01),("retry_pct","retry_fraction",.01),("success_pct","accepted_fraction",.01),
                           ("monthly_maintenance_pct","maintenance_year_fraction",.12)]:
        if getattr(args,name) is not None:
            cfg[key]=getattr(args,name)*scale
    for name,key in [("window_hours","day_window_h"),("months","horizon_months"),("changed_percent","updates_pct")]:
        if getattr(args,name) is None:
            setattr(args,name,cfg[key])
    if args.throughput_multiplier is None: args.throughput_multiplier=1
    if args.extra_output_tokens is None: args.extra_output_tokens=0
    if args.cache_write_tokens is None: args.cache_write_tokens=0
    if (args.cache_write_tokens or cfg["cached_tokens"]) and not args.cache_target:
        p.error("select the one endpoint with --cache-target PROVIDER MODEL MODE")
    if args.cache_write_tokens and args.cache_write_price is None:
        p.error("pass a provider-specific cache-write price per million tokens")
    if (args.changed_percent>100 or not 0 < cfg["accepted_fraction"] <=1 or not 0<=cfg["residual_fraction"]<=1 or
        args.throughput_multiplier<=0 or args.months<1 or cfg["lifetime_months"]<1 or not 0<args.window_hours<=24 or
        args.decode_tps==0 or args.prefill_tps==0):
        p.error("invalid fraction, service life, time window or throughput")
    if args.input_tokens == 0 and args.visible_tokens == 0 and not args.extra_output_tokens:
        p.error("the workload needs at least one input or visible output token")
    return args,cfg


def russian_market(args,cfg,machines,groups):
    plan=read_json(OUT/"region_ru_config.json")
    local_cfg=dict(cfg, electricity_usd_kwh=plan["electricity_rub_kwh"],pue=plan["pue"],
                   own_engineer_usd_mo=plan["own_labor_rub_mo"],rent_engineer_usd_mo=plan["rent_labor_rub_mo"],
                   own_engineer_node_usd_mo=plan["own_labor_rub_node_mo"],rent_engineer_node_usd_mo=plan["rent_labor_rub_node_mo"],
                   storage_usd_gb_month=plan["storage_rub_gb_month"],network_usd_gb=plan["network_rub_gb"])
    purchases=list(read_csv(OUT/"hardware_pricing.csv"))
    rental=list(read_csv(OUT/"rental_pricing.csv"))
    rows=[]
    jobs=ceil(args.vacancies*args.changed_percent/100)
    for system in plan["systems"]:
        node=next((n for n in machines if n.id==system["config"]),None)
        if node is None:
            continue
        gpu=next(r for r in purchases if r["currency"]=="RUB" and r["gpu"]==system["gpu"] and r["configuration"]==system["board"])
        rent=next(r for r in rental if r["currency"]=="RUB" and r["sku"]==system["rental_sku"] and int(r["gpu_count"])==node.gpus)
        capex=float(gpu["price"])*node.gpus+system["host_rub"]
        local_node=replace(node,capex=capex,rent_gpu_h=float(rent["rate"])/node.gpus)
        tokens=replace(groups[node.tokenizer],reasoning=args.reasoning_tokens if args.reasoning_tokens is not None else node.reasoning)
        state=fleet(local_node,tokens,jobs,args.window_hours,local_cfg,args.throughput_multiplier)
        rows.append(dict(config=node.id,jobs_day=jobs,gpus=state["gpus"],window_h=args.window_hours,
                         card_rub=gpu["price"],host_allowance_rub=system["host_rub"],instance_rub_hour=rent["rate"],
                         buy_capex_rub=state["capex"],own_opex_rub_month=state["own_opex_month"],rent_rub_month=state["rent_month"],
                         buy_tco_rub=as_months(state,args.months,local_cfg,0),rent_tco_rub=state["rent_month"]*args.months,
                         horizon_months=args.months,payback_vs_rent_mo=payback(state["capex"],state["own_opex_month"],state["rent_month"]),
                         hardware_source=gpu["source_url"],rental_source=rent["source_url"]))
    return rows


def api_capacity(cfg,apis):
    representative=[r for r in apis if [r["model"],r["mode"]] in (cfg["strong"],cfg["batch"],cfg["budget"]) or
                    (r["provider"]=="Groq" and r["model"]=="openai/gpt-oss-20b")]
    rows=[]
    for r in representative:
        for population in cfg["tiers"]:
            for pct in cfg["update_percentages"]:
                jobs=ceil(population*pct/100)
                attempts=ceil(jobs*(1+cfg["retry_fraction"]))
                for hours in cfg["window_hours"]:
                    minutes=hours*60
                    rpm=attempts/minutes
                    input_tpm=r["input_tokens"]*rpm
                    output_tpm=(r["visible_tokens"]+r["reasoning_assumed"])*rpm
                    limits=cfg.get("documented_limits",{}).get(r["provider"]+"/"+r["model"],{})
                    published_tpm,published_rpm=limits.get("tpm"),limits.get("rpm")
                    rows.append(dict(provider=r["provider"],model=r["model"],mode=r["mode"],active_vacancies=population,
                                     update_pct=pct,jobs_day=jobs,window_h=hours,required_rpm=rpm,required_input_tpm=input_tpm,
                                     required_output_tpm=output_tpm,required_total_tpm=input_tpm+output_tpm,
                                     reference_developer_tpm=published_tpm,reference_developer_rpm=published_rpm,
                                     fits_published_tier=(rpm<=published_rpm and input_tpm+output_tpm<=published_tpm) if published_tpm else None))
    return rows


def token_uncertainty(args,cfg,apis,data):
    prices={(r["provider"],r["model"],r["mode"]):r for r in read_csv(args.prices)}
    rows=[]
    for item in apis:
        key=item["provider"],item["model"],item["mode"]
        rate=prices[key]
        for multiplier in (.75,1,1.25):
            for hidden in (0,128,512):
                # For uncertainty, vary billed lengths as a whole and assume no caching.
                ri=float(rate["input_usd_m"]) if args.input_price is None else args.input_price
                ro=float(rate["output_usd_m"]) if args.output_price is None else args.output_price
                tokens=Tokens(item["input_tokens"]*multiplier,item["visible_tokens"]*multiplier,hidden)
                cap=int(rate.get("max_input_at_price") or 32000)
                if tokens.input>cap or (rate["context_tokens"] and tokens.input+tokens.output>int(rate["context_tokens"])):
                    continue
                unit=api_attempt(tokens,ri,ro)*(1+cfg["retry_fraction"])
                rows.append(dict(provider=key[0],model=key[1],mode=key[2],token_multiplier=multiplier,reasoning_tokens=hidden,
                                 job_usd=unit,market_usd=unit*data["vacancies"]))
    return rows


def policy_scenarios(data,rates):
    observed=data["queue_totals"]
    snapshots=read_json(ROOT/"public/dashboard.json")["vacancies"]
    active=[v for v in snapshots if v["status"]=="open"]
    problem=sum(v["diagnostic_status"]=="problem" for v in active)
    definitions=[
        ("initial_market",data["vacancies"],"once","market"),
        ("daily_all_open_snapshot",data["open"],"one day","market"),
        ("all_active_history",observed["active"],f'{data["queue_days"]} days',"market"),
        ("all_significant_history",observed["unique_jobs"],f'{data["queue_days"]} days',"market"),
        ("new_review_triplets",observed["three_new_reviews"],f'{data["queue_days"]} days',"market"),
        ("observed_conversion_transitions_proxy",observed["conversion_band_changed"],f'{data["queue_days"]} days',"market"),
        ("open_problem_diagnoses",problem,"one day","demo only"),
        ("new_publication_as_first_text",observed["published"],f'{data["queue_days"]} days',"market"),
        ("edited_descriptions",None,"revision history unavailable","market")]
    return [dict(policy=policy,scope=scope,period=period,jobs=n,architecture=architecture,usd=n*rate if n is not None else None)
            for policy,n,period,scope in definitions for architecture,rate in rates.items()]


def main():
    args,cfg=parse()
    if args.qwen_tokenizer: measure(args.qwen_tokenizer)
    groups=workloads(args)
    market=read_json(OUT/"market_profile.json")
    market["demo"]=read_json(OUT/"corpus_hash.json")["pairs"]
    machines=nodes(list(read_csv(args.nodes)),args)
    if not machines:
        raise ValueError("The node sheet is empty")
    apis=api_rows(args,cfg,groups,market)
    args.api_results=apis
    rates={}
    for key in ("strong","batch","budget"):
        match=next((r for r in apis if [r["model"],r["mode"]]==cfg[key]),None)
        if match is None:
            raise ValueError(f"Missing {key} quote {cfg[key]}; edit the config to match this sheet.")
        rates[key]=match["job_usd"]
    jobs=ceil(args.vacancies*args.changed_percent/100)
    print(f"{market['demo']} saved pairs, {market['vacancies']} market vacancies, {market['open']} open.")
    for label,unit in rates.items():
        print(f"{label}: ${unit:.6f}/job, ${unit*market['vacancies']:,.2f} initial market, ${unit*jobs*30:,.2f}/month for {jobs} jobs/day.")
    if args.out is None:
        return
    args.out.mkdir(parents=True,exist_ok=True)
    scenarios,capacity=grid(args,cfg,market,rates,machines,groups)
    tco,rec,thresholds=tco_and_crossover(args,cfg,rates,machines,groups)
    through=[]
    for n in machines:
        w=replace(groups[n.tokenizer],reasoning=args.reasoning_tokens if args.reasoning_tokens is not None else n.reasoning)
        for label,mult in (("pessimistic",.5),("base",1),("optimistic",1.5)):
            tps=args.throughput_multiplier*mult
            time=(w.input/n.prefill+w.output/n.decode)/tps
            for name,count in [("saved_demo",market["demo"]),("all_market",market["vacancies"]),("active_market",market["open"]),("daily",jobs)]:
                f=fleet(n,w,count,args.window_hours,cfg,tps)
                through.append(dict(config=n.id,scenario=label,queue=name,jobs=count,window_h=args.window_hours,
                                    prefill_tps=n.prefill*tps,decode_tps=n.decode*tps,jobs_per_hour=3600/time/(1+cfg["retry_fraction"]),
                                    elapsed_hours=f["elapsed_h"],installed_gpus=f["gpus"],gpu_hours=f["gpu_hours"],
                                    compute_rental_only=f["rent_h"]*n.gpus*n.rent_gpu_h))
    for name,rows in [("api_unit_cost",apis),("workload_policies",policy_scenarios(market,rates)),("cost_scenarios",scenarios),("gpu_capacity",capacity),("tco",tco),("api_capacity",api_capacity(cfg,apis)),("regional_rub",russian_market(args,cfg,machines,groups)),("token_uncertainty",token_uncertainty(args,cfg,apis,market)),("payback",rec),
                      ("break_even",thresholds),("cascade",cascades(args,cfg,rates,machines,groups)),("sensitivity",sensitivity(args,cfg,rates,machines,groups)),
                      ("throughput_scenarios",through)]:
        dump(args.out,name,rows)


if __name__=="__main__":
    try:
        main()
    except ValueError as exc:
        raise SystemExit(str(exc)) from exc
