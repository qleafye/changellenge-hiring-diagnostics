"""Estimate vacancy text-analysis costs from the saved synthetic corpus."""

import argparse
import json
from dataclasses import dataclass
from math import ceil, isfinite
from pathlib import Path
from statistics import mean
from typing import Callable

ROOT = Path(__file__).resolve().parents[1]
ASTRA_RATES = (8.0, 40.0)  # USD per million uncached input and output tokens.
BATCH_DISCOUNT = 0.5
STARTUP_HOURS = 10 / 60
DEPRECIATION_MONTHS = 36
MONTH_DAYS = 30
DEADLINE_HOURS = 24
FRAMING_TOKENS = 32
BASELINE_BYTES = (1678, 73913, 26428)
BASELINE_TOKENS = {
    "gpt-6.2-astra": (240, 13049, 4812),
    "gpt-oss-120b": (240, 13049, 4812),
    "Qwen3.6-27B-FP8": (237, 13752, 5192),
}
REASONING_TOKENS = {"gpt-6.2-astra": 128, "gpt-oss-120b": 128, "Qwen3.6-27B-FP8": 0}


@dataclass(frozen=True)
class Workload:
    input_tokens: float
    output_tokens: float

    def api_cost(self, requests: int) -> float:
        input_price, output_price = ASTRA_RATES
        return requests * (self.input_tokens * input_price + self.output_tokens * output_price) / 1_000_000


@dataclass(frozen=True)
class Gpu:
    model: str
    hardware: str
    rent_per_hour: float
    purchase: int
    power_kw: float
    prefill: int
    decode: int

    def hours_per_request(self, work: Workload, throughput: float) -> float:
        seconds = work.input_tokens / self.prefill + work.output_tokens / self.decode
        return seconds / (3600 * throughput)

    def power_cost_per_hour(self, electricity_price: float) -> float:
        return self.power_kw * electricity_price


GPUS = (
    Gpu("gpt-oss-120b", "RTX PRO 6000", 2.69, 10000, 0.75, 2500, 350),
    Gpu("Qwen3.6-27B-FP8", "L40S", 1.09, 8000, 0.50, 1500, 180),
)


def compact_json(value: object) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def read_corpus() -> tuple[list[str], list[str], list[str]]:
    prompt = (ROOT / "ai/prompt.md").read_text(encoding="utf-8")
    packets = json.loads((ROOT / "ai/inputs.json").read_text(encoding="utf-8"))
    insights = json.loads((ROOT / "public/insights.json").read_text(encoding="utf-8"))
    if not insights or not set(insights) <= set(packets):
        raise ValueError("Expected saved insights with matching input packets.")
    inputs = [compact_json({"vacancy_id": vacancy_id, **packet}) for vacancy_id, packet in packets.items()]
    outputs = [compact_json(insight) for insight in insights.values()]
    return [prompt], inputs, outputs


def local_counters(qwen_tokenizer: Path) -> dict[str, Callable[[str], int]]:
    try:
        import tiktoken
        from tokenizers import Tokenizer
    except ImportError as error:
        raise ValueError("--qwen-tokenizer requires the optional tiktoken and tokenizers packages.") from error

    astra_proxy = tiktoken.get_encoding("o200k_base")
    harmony = tiktoken.get_encoding("o200k_harmony")
    qwen = Tokenizer.from_file(str(qwen_tokenizer))
    return {
        "gpt-6.2-astra": lambda value: len(astra_proxy.encode_ordinary(value)),
        "gpt-oss-120b": lambda value: len(harmony.encode_ordinary(value)),
        "Qwen3.6-27B-FP8": lambda value: len(qwen.encode(value, add_special_tokens=False).ids),
    }


def measure(
    corpus: tuple[list[str], list[str], list[str]],
    qwen_tokenizer: Path | None,
    extra_output: int,
) -> dict[str, Workload]:
    byte_counts = tuple(sum(len(value.encode("utf-8")) for value in group) for group in corpus)
    counters = local_counters(qwen_tokenizer) if qwen_tokenizer is not None else {}
    mode = "local tokenizers (Astra uses public o200k_base as a proxy)" if counters else "calibrated UTF-8 byte proxy"
    print(f"Corpus: {len(corpus[1])} input packets, {len(corpus[2])} responses. Counting: {mode}.")
    print(f"UTF-8 bytes (prompt / mean packet / mean response): {byte_counts[0]:,} / "
          f"{byte_counts[1] / len(corpus[1]):,.1f} / {byte_counts[2] / len(corpus[2]):,.1f}")
    print("| Model | Prompt | Mean packet | Mean visible output | Planned input | Planned output |")
    print("|---|---:|---:|---:|---:|---:|")
    workloads = {}
    for model, baseline in BASELINE_TOKENS.items():
        if model in counters:
            count = counters[model]
            prompt, packet, visible = (mean(count(text) for text in group) for group in corpus)
        else:
            prompt, packet, visible = (
                tokens * size / (calibration_size * len(group))
                for tokens, size, calibration_size, group in zip(baseline, byte_counts, BASELINE_BYTES, corpus)
            )
        work = Workload(prompt + packet + FRAMING_TOKENS, visible + REASONING_TOKENS[model] + extra_output)
        workloads[model] = work
        print(f"| {model} | {prompt:.1f} | {packet:.1f} | {visible:.1f} | "
              f"{work.input_tokens:.1f} | {work.output_tokens:.1f} |")
    return workloads


def print_api(volumes: list[tuple[str, int]], work: Workload) -> None:
    print("\n| Job | Requests | M input tokens | M output tokens | Standard USD | Batch USD |")
    print("|---|---:|---:|---:|---:|---:|")
    for label, requests in volumes:
        standard = work.api_cost(requests)
        print(f"| {label} | {requests:,} | {requests * work.input_tokens / 1_000_000:.3f} | "
              f"{requests * work.output_tokens / 1_000_000:.3f} | {standard:,.2f} | "
              f"{standard * BATCH_DISCOUNT:,.2f} |")


def print_gpu(
    gpu: Gpu,
    volumes: list[tuple[str, int]],
    workloads: dict[str, Workload],
    throughput: float,
    electricity_price: float,
) -> None:
    hours_per_request = gpu.hours_per_request(workloads[gpu.model], throughput)
    electricity = gpu.power_cost_per_hour(electricity_price)
    depreciation = gpu.purchase / DEPRECIATION_MONTHS
    batch_per_request = workloads["gpt-6.2-astra"].api_cost(1) * BATCH_DISCOUNT
    print(f"\n{gpu.model} on {gpu.hardware}")
    print("| Job | Single GPU hours | GPUs for 24 h | Rent USD | Own electricity USD |")
    print("|---|---:|---:|---:|---:|")
    for label, requests in volumes:
        compute_hours = requests * hours_per_request
        hours = compute_hours + (STARTUP_HOURS if requests else 0)
        gpus = ceil(compute_hours / (DEADLINE_HOURS - STARTUP_HOURS))
        print(f"| {label} | {hours:,.2f} | {gpus:,} | "
              f"{hours * gpu.rent_per_hour:,.2f} | {hours * electricity:,.2f} |")

    comparisons = (
        ("Rent vs Batch", STARTUP_HOURS * gpu.rent_per_hour, batch_per_request - hours_per_request * gpu.rent_per_hour),
        ("Own vs Batch", depreciation / MONTH_DAYS + STARTUP_HOURS * electricity,
         batch_per_request - hours_per_request * electricity),
        ("Own vs rent", depreciation / MONTH_DAYS - STARTUP_HOURS * (gpu.rent_per_hour - electricity),
         hours_per_request * (gpu.rent_per_hour - electricity)),
    )
    max_daily = int((DEADLINE_HOURS - STARTUP_HOURS) / hours_per_request)
    print(f"Steady capacity: {max_daily:,} requests/day/GPU. Depreciation: ${depreciation:,.2f}/month/GPU.")
    for label, fixed_cost, savings_per_request in comparisons:
        if savings_per_request <= 0:
            print(f"{label}: no crossover at these rates.")
            continue
        crossover = max(1, ceil(fixed_cost / savings_per_request))
        limit = " (above single-GPU daily capacity)" if crossover > max_daily else ""
        print(f"{label}: {crossover:,} requests/day{limit}.")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--changed-percent", type=float, default=1, help="daily percent of changed vacancies")
    parser.add_argument("--throughput-multiplier", type=float, default=1, help="scale both GPU token rates")
    parser.add_argument("--extra-output-tokens", type=int, default=0, help="extra output tokens per request")
    parser.add_argument("--electricity-price", type=float, default=0.15, help="USD per kWh")
    parser.add_argument("--qwen-tokenizer", type=Path, help="use local tokenizers and the given Qwen tokenizer.json")
    args = parser.parse_args()
    if not 0 <= args.changed_percent <= 100:
        parser.error("changed-percent must be between 0 and 100.")
    if not isfinite(args.throughput_multiplier) or args.throughput_multiplier <= 0:
        parser.error("throughput-multiplier must be finite and positive.")
    if not isfinite(args.electricity_price) or args.electricity_price < 0 or args.extra_output_tokens < 0:
        parser.error("electricity-price and extra-output-tokens must be non-negative.")

    corpus = read_corpus()
    volumes = [("Saved demo", len(corpus[1]))]
    for size in (10_000, 100_000, 1_000_000):
        volumes.append((f"{size:,} initial", size))
        volumes.append((f"{size:,} daily", ceil(size * args.changed_percent / 100)))
    workloads = measure(corpus, args.qwen_tokenizer, args.extra_output_tokens)
    print_api(volumes, workloads["gpt-6.2-astra"])
    for gpu in GPUS:
        print_gpu(gpu, volumes, workloads, args.throughput_multiplier, args.electricity_price)


if __name__ == "__main__":
    main()
