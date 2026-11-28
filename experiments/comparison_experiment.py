"""Compare chaining and linear-probing lookup costs."""

import csv
import math
import random
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

from src.hash_table import HashTable
from src.linear_hash_table import LinearHashTable


CAPACITY = 4093
TARGET_LOADS = tuple(value / 10 for value in range(1, 10))
RANDOM_SEED = 20261128
OUTPUT_DIR = Path(__file__).resolve().parent


@dataclass(frozen=True)
class ProbeAverages:
    successful_mean: float
    unsuccessful_mean: float
    successful_query_count: int
    unsuccessful_query_count: int


@dataclass(frozen=True)
class TheoreticalProbeCounts:
    chaining_successful: float
    chaining_unsuccessful: float
    linear_successful: float
    linear_unsuccessful: float


@dataclass(frozen=True)
class ComparisonResult:
    target_load: float
    item_count: int
    capacity: int
    actual_load: float
    chaining_successful_measured: float
    chaining_successful_theoretical: float
    chaining_unsuccessful_measured: float
    chaining_unsuccessful_theoretical: float
    linear_successful_measured: float
    linear_successful_theoretical: float
    linear_unsuccessful_measured: float
    linear_unsuccessful_theoretical: float


def _mean(values: list[int], query_kind: str) -> float:
    if not values:
        raise ValueError(f"{query_kind} queries must not be empty")
    return sum(values) / len(values)


def _chaining_probe_count(
    table: HashTable,
    key: str,
    expected_present: bool,
) -> int:
    node = table._buckets[table._bucket_index(key)]
    comparisons = 0

    while node is not None:
        comparisons += 1
        if node.key == key:
            if not expected_present:
                raise RuntimeError(f"missing probe is present in the table: {key}")
            return comparisons
        node = node.next

    if expected_present:
        raise RuntimeError(f"stored key was not found: {key}")
    return comparisons


def measure_chaining_probes(
    table: HashTable,
    successful_queries: Sequence[str],
    unsuccessful_queries: Sequence[str],
) -> ProbeAverages:
    """Measure compared chain nodes for present and absent keys."""
    successful_counts = [
        _chaining_probe_count(table, key, expected_present=True)
        for key in successful_queries
    ]
    unsuccessful_counts = [
        _chaining_probe_count(table, key, expected_present=False)
        for key in unsuccessful_queries
    ]
    return ProbeAverages(
        successful_mean=_mean(successful_counts, "successful"),
        unsuccessful_mean=_mean(unsuccessful_counts, "unsuccessful"),
        successful_query_count=len(successful_counts),
        unsuccessful_query_count=len(unsuccessful_counts),
    )


def _linear_probe_count(
    table: LinearHashTable,
    key: str,
    expected_present: bool,
) -> int:
    value = table.get(key)
    if (value is not None) != expected_present:
        if expected_present:
            raise RuntimeError(f"stored key was not found: {key}")
        raise RuntimeError(f"missing probe is present in the table: {key}")
    return table.last_probe_count


def measure_linear_probes(
    table: LinearHashTable,
    successful_queries: Sequence[str],
    unsuccessful_queries: Sequence[str],
) -> ProbeAverages:
    """Measure actual slot probes reported by the linear-probing table."""
    successful_counts = [
        _linear_probe_count(table, key, expected_present=True)
        for key in successful_queries
    ]
    unsuccessful_counts = [
        _linear_probe_count(table, key, expected_present=False)
        for key in unsuccessful_queries
    ]
    return ProbeAverages(
        successful_mean=_mean(successful_counts, "successful"),
        unsuccessful_mean=_mean(unsuccessful_counts, "unsuccessful"),
        successful_query_count=len(successful_counts),
        unsuccessful_query_count=len(unsuccessful_counts),
    )


def theoretical_probe_counts(actual_load: float) -> TheoreticalProbeCounts:
    """Return expected costs for separate chaining and linear probing."""
    if not 0 <= actual_load < 1:
        raise ValueError("actual_load must be at least 0 and less than 1")
    return TheoreticalProbeCounts(
        chaining_successful=1 + actual_load / 2,
        chaining_unsuccessful=actual_load,
        linear_successful=(1 + 1 / (1 - actual_load)) / 2,
        linear_unsuccessful=(1 + 1 / (1 - actual_load) ** 2) / 2,
    )


def _random_urls(
    generator: random.Random,
    count: int,
    used_urls: set[str],
) -> list[str]:
    urls = []
    while len(urls) < count:
        token = generator.getrandbits(128)
        url = f"https://example.com/{token:032x}"
        if url not in used_urls:
            used_urls.add(url)
            urls.append(url)
    return urls


def _measure_load(
    target_load: float,
    generator: random.Random,
    used_urls: set[str],
) -> ComparisonResult:
    item_count = int(CAPACITY * target_load)
    urls = _random_urls(generator, item_count * 2, used_urls)
    stored_urls = urls[:item_count]
    missing_urls = urls[item_count:]

    chaining = HashTable(initial_capacity=CAPACITY, max_load=None)
    linear = LinearHashTable(initial_capacity=CAPACITY, max_load=None)
    for index, url in enumerate(stored_urls):
        value = str(index)
        chaining.put(url, value)
        linear.put(url, value)

    for table in (chaining, linear):
        if len(table) != item_count or table.capacity != CAPACITY:
            raise RuntimeError("table size or capacity differs from the experiment setup")

    chaining_averages = measure_chaining_probes(
        chaining,
        successful_queries=stored_urls,
        unsuccessful_queries=missing_urls,
    )
    linear_averages = measure_linear_probes(
        linear,
        successful_queries=stored_urls,
        unsuccessful_queries=missing_urls,
    )
    actual_load = len(chaining) / chaining.capacity
    theory = theoretical_probe_counts(actual_load)

    return ComparisonResult(
        target_load=target_load,
        item_count=item_count,
        capacity=chaining.capacity,
        actual_load=actual_load,
        chaining_successful_measured=chaining_averages.successful_mean,
        chaining_successful_theoretical=theory.chaining_successful,
        chaining_unsuccessful_measured=chaining_averages.unsuccessful_mean,
        chaining_unsuccessful_theoretical=theory.chaining_unsuccessful,
        linear_successful_measured=linear_averages.successful_mean,
        linear_successful_theoretical=theory.linear_successful,
        linear_unsuccessful_measured=linear_averages.unsuccessful_mean,
        linear_unsuccessful_theoretical=theory.linear_unsuccessful,
    )


def _write_csv(results: list[ComparisonResult]) -> Path:
    path = OUTPUT_DIR / "comparison.csv"
    with path.open("w", newline="", encoding="utf-8") as output:
        writer = csv.writer(output, lineterminator="\n")
        writer.writerow(
            (
                "target_load",
                "item_count",
                "capacity",
                "actual_load",
                "queries_per_type",
                "seed",
                "chaining_successful_measured",
                "chaining_successful_theoretical",
                "chaining_unsuccessful_measured",
                "chaining_unsuccessful_theoretical",
                "linear_successful_measured",
                "linear_successful_theoretical",
                "linear_unsuccessful_measured",
                "linear_unsuccessful_theoretical",
            )
        )
        for result in results:
            writer.writerow(
                (
                    f"{result.target_load:.1f}",
                    result.item_count,
                    result.capacity,
                    f"{result.actual_load:.9f}",
                    result.item_count,
                    RANDOM_SEED,
                    f"{result.chaining_successful_measured:.6f}",
                    f"{result.chaining_successful_theoretical:.6f}",
                    f"{result.chaining_unsuccessful_measured:.6f}",
                    f"{result.chaining_unsuccessful_theoretical:.6f}",
                    f"{result.linear_successful_measured:.6f}",
                    f"{result.linear_successful_theoretical:.6f}",
                    f"{result.linear_unsuccessful_measured:.6f}",
                    f"{result.linear_unsuccessful_theoretical:.6f}",
                )
            )
    return path


def _write_svg(results: list[ComparisonResult]) -> Path:
    width, height = 1080, 850
    left, right = 105, 35
    plot_width = width - left - right
    min_load = min(result.actual_load for result in results)
    max_load = max(result.actual_load for result in results)

    def x_position(load: float) -> float:
        return left + (load - min_load) / (max_load - min_load) * plot_width

    panels = (
        (
            "성공 조회",
            "chaining_successful_measured",
            "chaining_successful_theoretical",
            "linear_successful_measured",
            "linear_successful_theoretical",
            115,
            250,
        ),
        (
            "실패 조회",
            "chaining_unsuccessful_measured",
            "chaining_unsuccessful_theoretical",
            "linear_unsuccessful_measured",
            "linear_unsuccessful_theoretical",
            485,
            250,
        ),
    )
    series = (
        ("체이닝 실측", "#1769aa", False),
        ("체이닝 이론", "#1769aa", True),
        ("선형 탐지 실측", "#d06b16", False),
        ("선형 탐지 이론", "#d06b16", True),
    )
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}">',
        '<rect width="100%" height="100%" fill="white"/>',
        '<text x="540" y="34" text-anchor="middle" font-size="21">'
        "체이닝과 선형 탐지의 평균 조회 비용</text>",
    ]

    for index, (label, color, dashed) in enumerate(series):
        x = left + index * 235
        y = 72
        dash_attribute = ' stroke-dasharray="7 5"' if dashed else ""
        parts.extend(
            (
                f'<line x1="{x}" y1="{y}" x2="{x+32}" y2="{y}" '
                f'stroke="{color}" stroke-width="2.5"{dash_attribute}/>',
                f'<text x="{x+40}" y="{y+5}" font-size="13">{label}</text>',
            )
        )

    for panel_index, panel in enumerate(panels):
        (
            title,
            chaining_measured_field,
            chaining_theoretical_field,
            linear_measured_field,
            linear_theoretical_field,
            top,
            plot_height,
        ) = panel
        bottom = top + plot_height
        fields = (
            chaining_measured_field,
            chaining_theoretical_field,
            linear_measured_field,
            linear_theoretical_field,
        )
        max_value = max(getattr(result, field) for result in results for field in fields)
        y_max = max(1, math.ceil(max_value * 1.1))

        def y_position(value: float) -> float:
            return top + (y_max - value) / y_max * plot_height

        parts.append(
            f'<text x="{left}" y="{top-22}" font-size="17" font-weight="bold">'
            f"{title}</text>"
        )
        for tick in range(6):
            value = y_max * tick / 5
            y = y_position(value)
            parts.extend(
                (
                    f'<line x1="{left}" y1="{y:.2f}" x2="{width-right}" '
                    f'y2="{y:.2f}" stroke="#dddddd"/>',
                    f'<text x="{left-12}" y="{y+5:.2f}" text-anchor="end" '
                    f'font-size="12">{value:.1f}</text>',
                )
            )

        for result in results:
            x = x_position(result.actual_load)
            parts.extend(
                (
                    f'<line x1="{x:.2f}" y1="{top}" x2="{x:.2f}" '
                    f'y2="{bottom}" stroke="#eeeeee"/>',
                    f'<text x="{x:.2f}" y="{bottom+19}" text-anchor="middle" '
                    f'font-size="11">{result.actual_load:.2f}</text>',
                )
            )

        parts.extend(
            (
                f'<line x1="{left}" y1="{top}" x2="{left}" y2="{bottom}" '
                'stroke="#333333"/>',
                f'<line x1="{left}" y1="{bottom}" x2="{width-right}" '
                f'y2="{bottom}" stroke="#333333"/>',
            )
        )
        if panel_index == 0:
            parts.append(
                f'<text x="25" y="{top + plot_height/2}" text-anchor="middle" '
                f'font-size="14" transform="rotate(-90 25 {top + plot_height/2})">'
                "평균 탐색 비용 (노드/슬롯)</text>"
            )
        if panel_index == 1:
            parts.append(
                f'<text x="{left + plot_width/2}" y="{height-18}" '
                'text-anchor="middle" font-size="14">'
                "실제 적재율 (항목 수 / 용량)</text>"
            )

        for field, (_, color, dashed) in zip(fields, series):
            points = " ".join(
                f"{x_position(result.actual_load):.2f},"
                f"{y_position(getattr(result, field)):.2f}"
                for result in results
            )
            dash_attribute = ' stroke-dasharray="7 5"' if dashed else ""
            parts.append(
                f'<polyline points="{points}" fill="none" stroke="{color}" '
                f'stroke-width="2.5"{dash_attribute}/>'
            )
            for result in results:
                x = x_position(result.actual_load)
                y = y_position(getattr(result, field))
                parts.append(
                    f'<circle cx="{x:.2f}" cy="{y:.2f}" r="3.5" fill="{color}"/>'
                )

    parts.append("</svg>")
    path = OUTPUT_DIR / "comparison.svg"
    path.write_text("\n".join(parts) + "\n", encoding="utf-8")
    return path


def main() -> None:
    generator = random.Random(RANDOM_SEED)
    used_urls: set[str] = set()
    results = [
        _measure_load(target_load, generator, used_urls)
        for target_load in TARGET_LOADS
    ]
    csv_path = _write_csv(results)
    svg_path = _write_svg(results)

    print(
        "target  items/capacity  actual  "
        "chaining success/failure  linear success/failure"
    )
    for result in results:
        print(
            f"{result.target_load:.1f}    "
            f"{result.item_count}/{result.capacity}    "
            f"{result.actual_load:.4f}    "
            f"{result.chaining_successful_measured:.4f}/"
            f"{result.chaining_unsuccessful_measured:.4f}    "
            f"{result.linear_successful_measured:.4f}/"
            f"{result.linear_unsuccessful_measured:.4f}"
        )
    print(f"Wrote {csv_path} and {svg_path}")


if __name__ == "__main__":
    main()
