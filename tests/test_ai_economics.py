"""Arithmetic checks for the standalone study. No inference, full dataset or network required."""
import json
import sys
import subprocess
from math import ceil
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
from ai_economics_model import Node, Tokens, api_attempt, cash_tco, fleet, payback
from profile_ai_economics import OUT, read_csv, read_json, source_digest


def test_cache_read_write_and_reasoning_each_charged_once():
    t = Tokens(input=1000, visible=80, reasoning=20)
    assert api_attempt(t,10,20,2,200,100,12.5) == pytest.approx((7000+400+1250+2000)/1e6)
    with pytest.raises(ValueError):
        api_attempt(t,10,20,2,950,100,12.5)


def test_step_at_capacity_and_billed_startup_for_every_replica():
    node=Node("test","model","counter",1,1200,0.8,0.1,0.5,0,2.0,1,1,0)
    cfg=dict(retry_fraction=0,backup_fraction=0,rent_billing_quantum_s=1,network_gb_attempt=0,network_usd_gb=0,pue=1,
             electricity_usd_kwh=1,maintenance_year_fraction=0,own_engineer_usd_mo=0,rent_engineer_usd_mo=0,storage_usd_gb_month=0)
    tokens=Tokens(1800,0,0)
    first=fleet(node,tokens,1,1,cfg)
    twice=fleet(node,tokens,2,1,cfg)
    assert (first["nodes"],twice["nodes"]) == (1,2)
    assert twice["elapsed_h"] == 1
    assert twice["rent_month"] == 2*2*30
    assert twice["own_opex_month"] == pytest.approx(30*(2*.8+46*.1))
    assert cash_tco(1000,20,12,.15)==1090
    assert payback(1000,30,20) is None
    assert payback(1000,20,30)==100
    assert fleet(node,tokens,0,1,cfg)["rent_month"] == 0


def test_saved_corpus_and_queue_are_internally_consistent():
    paths=[ROOT/"ai/prompt.md",ROOT/"ai/inputs.json",ROOT/"public/insights.json",OUT/"output_schema.json"]
    assert source_digest(paths)==read_json(OUT/"corpus_hash.json")["sources_lf_sha256"]
    data=read_json(OUT/"market_profile.json")
    assert data["vacancies"]==data["open"]+data["closed_hired"]+data["withdrawn"]
    history=list(read_csv(OUT/"historical_queue.csv"))
    assert sum(int(r["unique_jobs"]) for r in history)==data["queue_totals"]["unique_jobs"]
    assert all(int(r["unique_jobs"])<=int(r["active"]) for r in history)
    packets=read_json(ROOT/"ai/inputs.json")
    cases=[json.loads(line) for line in (OUT/"evaluation_dataset.jsonl").read_text(encoding="utf8").splitlines()]
    assert {c["vacancy_id"] for c in cases}==packets.keys()
    assert all(c["input_hash"]==packets[c["vacancy_id"]]["input_hash"] for c in cases)


def test_capacity_and_cascade_cost_bounds():
    for r in read_csv(OUT/"gpu_capacity.csv"):
        assert float(r["elapsed_h"])<=float(r["window_h"])+1e-8
    for r in read_csv(OUT/"cascade.csv"):
        assert 0<=int(r["second_jobs_day"])<=int(r["jobs_day"])
        if r["first"]=="budget":
            rates=list(read_csv(OUT/"api_unit_cost.csv"))
            config=read_json(OUT/"economics_config.json")
            costs={k:next(float(x["job_usd"]) for x in rates if [x["model"],x["mode"]]==config[k]) for k in ("budget","batch")}
            # CSV monetary rates are rounded for display.
            assert float(r["month_usd"])==pytest.approx(30*(int(r["jobs_day"])*costs["budget"]+int(r["second_jobs_day"])*costs["batch"]),abs=.001)


def test_cached_write_and_rate_tier_rejections():
    cli=[sys.executable, str(ROOT/"scripts/estimate_ai_cost.py")]
    for opts, expected in [
        (["--input-tokens","40000"],"does not cover this length"),
        (["--cache-target","DeepSeek","deepseek-flash","peak","--cache-write-tokens","100","--cache-write-price","1"],"explicit paid cache writes"),
        (["--cached-tokens","100"],"select the one endpoint")]:
        run=subprocess.run(cli+opts,capture_output=True,text=True)
        assert run.returncode != 0
        assert expected in run.stderr


def test_first_active_vacancy_at_threshold():
    pct=read_json(OUT/"economics_config.json")["updates_pct"]
    for r in read_csv(OUT/"break_even.csv"):
        if r["first_jobs_day"]:
            n=int(r["active_vacancies_at_configured_change_pct"])
            target=int(r["first_jobs_day"])
            assert ceil((n-1)*pct/100)<target<=ceil(n*pct/100)
