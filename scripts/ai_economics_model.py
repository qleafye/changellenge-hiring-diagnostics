"""Capacity-constrained AI cost model. All rates are external scenario inputs."""
from dataclasses import dataclass
from math import ceil, isfinite


@dataclass(frozen=True)
class Tokens:
    input: float
    visible: float
    reasoning: float

    def __post_init__(self):
        if any(not isfinite(v) or v < 0 for v in (self.input, self.visible, self.reasoning)):
            raise ValueError("Token volumes must be finite and nonnegative")

    @property
    def output(self):
        return self.visible + self.reasoning


def api_attempt(tokens, input_rate, output_rate, cached_rate=None, cached_tokens=0, write_tokens=0, write_rate=None):
    """Cache hits replace input charges. Set zero unless the prefix is eligible and hit."""
    if (min(cached_tokens, write_tokens) < 0 or cached_tokens + write_tokens > tokens.input
        or (cached_tokens and cached_rate is None) or (write_tokens and write_rate is None)):
        raise ValueError("Cache read/write allocation or price is invalid.")
    if any(x < 0 or not isfinite(x) for x in (input_rate,output_rate,cached_rate or 0,write_rate or 0)):
        raise ValueError("Cache tokens exceed input or cache pricing is unavailable.")
    return ((tokens.input-cached_tokens-write_tokens)*input_rate + cached_tokens*(cached_rate or 0)
            + write_tokens*(write_rate or 0)
            + tokens.output*output_rate) / 1_000_000


@dataclass(frozen=True)
class Node:
    id: str
    model: str
    tokenizer: str
    gpus: int
    capex: float
    load_kw: float
    idle_kw: float
    startup_h: float
    volume_gb: float
    rent_gpu_h: float
    prefill: float
    decode: float
    reasoning: float


def fleet(node, tokens, requests, window, cfg, throughput=1):
    """Daily compute with a balanced independent request queue and identical replicas."""
    if window <= node.startup_h or window > 24 or throughput <= 0:
        raise ValueError("Window must fit startup and stay within a day; throughput must be positive")
    if requests <= 0:
        return dict(nodes=0, gpus=0, running_gpus=0, capex=0, active_h=0, elapsed_h=0, rent_h=0,
                    rent_month=0, own_opex_month=0, cash_if_owned_month=0, gpu_hours=0)
    attempts = requests * (1+cfg["retry_fraction"])
    seconds_per_attempt = (tokens.input/node.prefill + tokens.output/node.decode)/throughput
    # An attempt cannot be split between replicas. Ceiling includes an expected retry reserve.
    slots = int((window-node.startup_h)*3600/seconds_per_attempt)
    if slots < 1:
        raise ValueError("A single attempt does not fit this node/window.")
    running = ceil(ceil(attempts)/slots)
    installed = running + ceil(running*cfg["backup_fraction"])
    elapsed = node.startup_h + ceil(ceil(attempts)/running)*seconds_per_attempt/3600
    active = running*node.startup_h + attempts*seconds_per_attempt/3600
    quantum = cfg["rent_billing_quantum_s"]
    # Daily load-balancing gives replicas either floor(N/r) or ceil(N/r) attempts.
    blocks, longer = divmod(ceil(attempts), running)
    bill = sum(n*ceil((node.startup_h*3600 + each*seconds_per_attempt)/quantum)*quantum/3600
               for n,each in ((running-longer,blocks),(longer,blocks+1)))
    capex = installed*node.capex
    network = attempts*cfg["network_gb_attempt"]*cfg["network_usd_gb"]*30
    kwh = 30*cfg["pue"]*(active*node.load_kw + (24*installed-active)*node.idle_kw)
    own = kwh*cfg["electricity_usd_kwh"] + capex*cfg["maintenance_year_fraction"]/12 + cfg["own_engineer_usd_mo"] + network + installed*cfg.get("own_engineer_node_usd_mo", 0)
    rent = 30*bill*node.gpus*node.rent_gpu_h + running*node.volume_gb*cfg["storage_usd_gb_month"] + cfg["rent_engineer_usd_mo"] + network + running*cfg.get("rent_engineer_node_usd_mo", 0)
    return dict(nodes=installed, gpus=installed*node.gpus, running_gpus=running*node.gpus, capex=capex, active_h=active, elapsed_h=elapsed,
                rent_h=bill, rent_month=rent, own_opex_month=own, cash_if_owned_month=own, gpu_hours=active*node.gpus)


def cash_tco(capex, opex_month, months, residual):
    """Cumulative cash outflow less one end-of-horizon sale; excludes depreciation."""
    return capex * (1-residual) + months*opex_month


def payback(capex, local_monthly, alternative_monthly):
    saving = alternative_monthly-local_monthly
    return capex/saving if saving > 0 else None
