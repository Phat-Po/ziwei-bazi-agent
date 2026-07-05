"""流月边界：给定公历年份，输出 12 个流月的公历起止日期、月干支。

流月按节气切换（小寒→丑月、立春→寅月……大雪→子月），
不按农历初一，闰月并入前月——与 iztro-py 排盘口径一致。
"""

import sys
from datetime import date, timedelta
from functools import lru_cache
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import iztro_py
from engine.iztro_adapter import t

_ANCHOR_BIRTH = ("1988-8-8", 4, "男")

LUNAR_MONTH_NAMES = [
    "丑月（腊月）", "寅月（正月）", "卯月（二月）", "辰月（三月）",
    "巳月（四月）", "午月（五月）", "未月（六月）", "申月（七月）",
    "酉月（八月）", "戌月（九月）", "亥月（十月）", "子月（冬月）",
]

SOLAR_TERM_APPROX = [
    (1, 6), (2, 4), (3, 6), (4, 5), (5, 6), (6, 6),
    (7, 7), (8, 8), (9, 8), (10, 8), (11, 7), (12, 7),
]


def _gz_at(astrolabe, d: date) -> str:
    ds = f"{d.year}-{d.month}-{d.day}"
    h = astrolabe.horoscope(ds, 6)
    return t(h.monthly.heavenly_stem) + t(h.monthly.earthly_branch)


def _find_boundary(astrolabe, year: int, approx_month: int, approx_day: int) -> date:
    """Binary search for the exact date when the 流月 switches near a solar term."""
    center = date(year, approx_month, approx_day)
    lo = center - timedelta(days=3)
    hi = center + timedelta(days=3)
    gz_before = _gz_at(astrolabe, lo)
    while lo < hi:
        mid = lo + (hi - lo) // 2
        gz_mid = _gz_at(astrolabe, mid)
        if gz_mid == gz_before:
            lo = mid + timedelta(days=1)
        else:
            hi = mid
    return lo


@lru_cache(maxsize=8)
def monthly_boundaries(year: int) -> list[dict]:
    """Return 12 流月 entries for the given solar year.

    Each entry: {
        "index": 0-11,
        "lunar_name": "寅月（正月）",
        "ganzhi": "庚寅",
        "start": "2026-02-04",
        "end": "2026-03-05",
    }

    Months are ordered by start date (丑月 first, 子月 last within the year).
    The last month's end extends into next January.
    """
    astrolabe = iztro_py.by_solar(*_ANCHOR_BIRTH)
    boundaries = []
    for approx_m, approx_d in SOLAR_TERM_APPROX:
        bd = _find_boundary(astrolabe, year, approx_m, approx_d)
        gz = _gz_at(astrolabe, bd)
        boundaries.append((bd, gz))

    next_year_first = _find_boundary(astrolabe, year + 1, 1, 6)

    result = []
    for i, (start, gz) in enumerate(boundaries):
        if i + 1 < len(boundaries):
            end = boundaries[i + 1][0] - timedelta(days=1)
        else:
            end = next_year_first - timedelta(days=1)
        result.append({
            "index": i,
            "lunar_name": LUNAR_MONTH_NAMES[i],
            "ganzhi": gz,
            "start": start.isoformat(),
            "end": end.isoformat(),
        })
    return result


def _parse_date(solar_date: str) -> date:
    parts = solar_date.split("-")
    return date(int(parts[0]), int(parts[1]), int(parts[2]))


def month_for_date(year: int, solar_date: str) -> dict | None:
    """Find which 流月 a given solar date falls into."""
    target = _parse_date(solar_date)
    for m in monthly_boundaries(year):
        s = date.fromisoformat(m["start"])
        e = date.fromisoformat(m["end"])
        if s <= target <= e:
            return m
    prev = monthly_boundaries(year - 1)
    if prev:
        last = prev[-1]
        if date.fromisoformat(last["start"]) <= target <= date.fromisoformat(last["end"]):
            return last
    return None


def is_near_boundary(solar_date: str, threshold_days: int = 3) -> dict | None:
    """If the date is within threshold_days of a 流月 boundary, return warning info."""
    target = _parse_date(solar_date)
    year = target.year
    for m in monthly_boundaries(year):
        start = date.fromisoformat(m["start"])
        dist = abs((target - start).days)
        if 0 < dist <= threshold_days:
            return {
                "boundary_date": m["start"],
                "entering_month": m["ganzhi"],
                "lunar_name": m["lunar_name"],
                "days_from_boundary": dist,
            }
    return None
