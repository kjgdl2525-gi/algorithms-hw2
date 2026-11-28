"""Measure separate-chaining probe counts at several load factors."""

import csv
import math
import random
from dataclasses import dataclass
from pathlib import Path

from src.hash_table import HashTable


CAPACITY = 4093
TARGET_LOADS = (0.25, 0.5, 1, 2, 3, 4)
RANDOM_SEED = 20261128
OUTPUT_DIR = Path(__file__).resolve().parent


@dataclass(frozen=True)
class ProbeResult:
    target_load: float
    item_count: int
    capacity: int
    actual_load: float
    successful_measured: float
    successful_theoretical: float
    unsuccessful_measured: float
    unsuccessful_theoretical: float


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


def _node_comparisons(table: HashTable, key: str, expected_present: bool) -> int:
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


def _measure(
    target_load: float,
    generator: random.Random,
    used_urls: set[str],
) -> ProbeResult:
    item_count = int(CAPACITY * target_load)
    stored_urls = _random_urls(generator, item_count, used_urls)
    missing_urls = _random_urls(generator, item_count, used_urls)

    table = HashTable(initial_capacity=CAPACITY, max_load=None)
    for index, url in enumerate(stored_urls):
        table.put(url, str(index))

    if len(table) != item_count or table.capacity != CAPACITY:
        raise RuntimeError("table size or capacity differs from the experiment setup")

    successful_comparisons = sum(
        _node_comparisons(table, url, expected_present=True)
        for url in stored_urls
    )
    unsuccessful_comparisons = sum(
        _node_comparisons(table, url, expected_present=False)
        for url in missing_urls
    )
    actual_load = len(table) / table.capacity

    return ProbeResult(
        target_load=target_load,
        item_count=len(table),
        capacity=table.capacity,
        actual_load=actual_load,
        successful_measured=successful_comparisons / item_count,
        successful_theoretical=1 + actual_load / 2,
        unsuccessful_measured=unsuccessful_comparisons / item_count,
        unsuccessful_theoretical=actual_load,
    )


def _write_csv(results: list[ProbeResult]) -> Path:
    path = OUTPUT_DIR / "results.csv"
    with path.open("w", newline="", encoding="utf-8") as output:
        writer = csv.writer(output, lineterminator="\n")
        writer.writerow(
            (
                "target_load",
                "item_count",
                "capacity",
                "actual_load",
                "successful_measured",
                "successful_theoretical",
                "unsuccessful_measured",
                "unsuccessful_theoretical",
                "seed",
            )
        )
        for result in results:
            writer.writerow(
                (
                    f"{result.target_load:g}",
                    result.item_count,
                    result.capacity,
                    f"{result.actual_load:.9f}",
                    f"{result.successful_measured:.6f}",
                    f"{result.successful_theoretical:.6f}",
                    f"{result.unsuccessful_measured:.6f}",
                    f"{result.unsuccessful_theoretical:.6f}",
                    RANDOM_SEED,
                )
            )
    return path


def _write_svg(results: list[ProbeResult]) -> Path:
    width, height = 900, 560
    left, right, top, bottom = 90, 30, 95, 75
    plot_width = width - left - right
    plot_height = height - top - bottom
    min_load = min(result.actual_load for result in results)
    max_load = max(result.actual_load for result in results)
    max_value = max(
        value
        for result in results
        for value in (
            result.successful_measured,
            result.successful_theoretical,
            result.unsuccessful_measured,
            result.unsuccessful_theoretical,
        )
    )
    y_max = max(1, math.ceil(max_value * 1.1))

    def x_position(load: float) -> float:
        return left + (load - min_load) / (max_load - min_load) * plot_width

    def y_position(value: float) -> float:
        return top + (y_max - value) / y_max * plot_height

    series = (
        ("성공 실측", "successful_measured", "#1769aa", ""),
        ("성공 이론", "successful_theoretical", "#1769aa", "7 5"),
        ("실패 실측", "unsuccessful_measured", "#c43c35", ""),
        ("실패 이론", "unsuccessful_theoretical", "#c43c35", "7 5"),
    )
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}">',
        '<rect width="100%" height="100%" fill="white"/>',
        '<text x="450" y="34" text-anchor="middle" font-size="21">'
        "체이닝 해시 테이블 탐색 비용</text>",
    ]

    for tick in range(6):
        value = y_max * tick / 5
        y = y_position(value)
        parts.extend(
            (
                f'<line x1="{left}" y1="{y:.2f}" x2="{width-right}" '
                f'y2="{y:.2f}" stroke="#dddddd"/>',
                f'<text x="{left-12}" y="{y+5:.2f}" text-anchor="end" '
                f'font-size="13">{value:.1f}</text>',
            )
        )

    for result in results:
        x = x_position(result.actual_load)
        parts.extend(
            (
                f'<line x1="{x:.2f}" y1="{top}" x2="{x:.2f}" '
                f'y2="{height-bottom}" stroke="#eeeeee"/>',
                f'<text x="{x:.2f}" y="{height-bottom+24}" text-anchor="middle" '
                f'font-size="13">{result.target_load:g}</text>',
            )
        )

    parts.extend(
        (
            f'<line x1="{left}" y1="{top}" x2="{left}" y2="{height-bottom}" '
            'stroke="#333333"/>',
            f'<line x1="{left}" y1="{height-bottom}" x2="{width-right}" '
            f'y2="{height-bottom}" stroke="#333333"/>',
            f'<text x="25" y="{top + plot_height/2}" text-anchor="middle" '
            f'font-size="15" transform="rotate(-90 25 {top + plot_height/2})">'
            "평균 노드 비교 수</text>",
            f'<text x="{left + plot_width/2}" y="{height-18}" text-anchor="middle" '
            'font-size="15">적재율 (실제 항목 수 / 버킷 수)</text>',
        )
    )

    for label, field, color, dash in series:
        points = " ".join(
            f"{x_position(result.actual_load):.2f},"
            f"{y_position(getattr(result, field)):.2f}"
            for result in results
        )
        dash_attribute = f' stroke-dasharray="{dash}"' if dash else ""
        parts.append(
            f'<polyline points="{points}" fill="none" stroke="{color}" '
            f'stroke-width="2.5"{dash_attribute}/>'
        )
        for result in results:
            x = x_position(result.actual_load)
            y = y_position(getattr(result, field))
            parts.append(
                f'<circle cx="{x:.2f}" cy="{y:.2f}" r="4" fill="{color}"/>'
            )

    legend_items = (
        ("성공 실측", "#1769aa", ""),
        ("성공 이론", "#1769aa", "7 5"),
        ("실패 실측", "#c43c35", ""),
        ("실패 이론", "#c43c35", "7 5"),
    )
    for index, (label, color, dash) in enumerate(legend_items):
        x = left + (index % 2) * 220
        y = 62 + (index // 2) * 20
        dash_attribute = f' stroke-dasharray="{dash}"' if dash else ""
        parts.extend(
            (
                f'<line x1="{x}" y1="{y}" x2="{x+32}" y2="{y}" '
                f'stroke="{color}" stroke-width="2.5"{dash_attribute}/>',
                f'<text x="{x+40}" y="{y+5}" font-size="13">{label}</text>',
            )
        )

    parts.append("</svg>")
    path = OUTPUT_DIR / "results.svg"
    path.write_text("\n".join(parts) + "\n", encoding="utf-8")
    return path


def main() -> None:
    generator = random.Random(RANDOM_SEED)
    used_urls: set[str] = set()
    results = [
        _measure(target_load, generator, used_urls)
        for target_load in TARGET_LOADS
    ]
    csv_path = _write_csv(results)
    svg_path = _write_svg(results)

    print(
        "target  entries/capacity  actual  "
        "success measured/theory  failure measured/theory"
    )
    for result in results:
        print(
            f"{result.target_load:>5g}    "
            f"{result.item_count}/{result.capacity}    "
            f"{result.actual_load:.4f}    "
            f"{result.successful_measured:.4f}/{result.successful_theoretical:.4f}    "
            f"{result.unsuccessful_measured:.4f}/"
            f"{result.unsuccessful_theoretical:.4f}"
        )
    print(f"Wrote {csv_path} and {svg_path}")


if __name__ == "__main__":
    main()
