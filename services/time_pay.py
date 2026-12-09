"""TIME PAY: show a price as the hours of part-time work it takes to earn it."""
from __future__ import annotations

from dataclasses import dataclass

# 2026년 최저임금(시간급). 최저임금위원회 의결(2025-07-10), 고용노동부 고시.
MIN_WAGE_2026 = 10_320


@dataclass(frozen=True)
class WorkTime:
    total_minutes: int
    hours: int
    minutes: int
    days_at_5h: float
    days_at_8h: float


def work_time_for_price(price: int, hourly_wage: int) -> WorkTime | None:
    """Return how long one must work at ``hourly_wage`` to earn ``price`` (before tax)."""
    if price <= 0 or hourly_wage <= 0:
        return None
    exact_hours = price / hourly_wage
    total_minutes = max(1, round(exact_hours * 60))
    return WorkTime(
        total_minutes=total_minutes,
        hours=total_minutes // 60,
        minutes=total_minutes % 60,
        days_at_5h=exact_hours / 5,
        days_at_8h=exact_hours / 8,
    )


def format_work_time(work: WorkTime) -> str:
    if work.hours == 0:
        return f"{work.minutes}분"
    if work.minutes == 0:
        return f"{work.hours}시간"
    return f"{work.hours}시간 {work.minutes}분"


def format_days(days: float) -> str:
    if days < 0.1:
        return "0.1일 미만"
    return f"{days:.1f}일"


def share_of_income(price: int, monthly_income: int) -> float | None:
    """Price as a percentage of monthly income; None when income is not entered."""
    if price <= 0 or monthly_income <= 0:
        return None
    return price / monthly_income * 100
