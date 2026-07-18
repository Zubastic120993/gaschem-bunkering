"""Fuel-grade flags and labels used by plan, monitoring, trends, and reports."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class FuelGradesActive:
    hfo: bool
    mgo: bool


def grade_is_ordered(ordered_mt: float | None) -> bool:
    return ordered_mt is not None and ordered_mt > 0


def fuel_grades_active(info) -> FuelGradesActive:
    return FuelGradesActive(
        hfo=grade_is_ordered(getattr(info, "hfo_ordered_mt", 0)),
        mgo=grade_is_ordered(getattr(info, "mgo_ordered_mt", 0)),
    )


def is_hfo_grade(grade: str) -> bool:
    if not grade:
        return False
    g = grade.upper()
    return "HFO" in g or "VLSFO" in g


def is_mgo_grade(grade: str) -> bool:
    if not grade:
        return False
    g = grade.upper()
    return "MGO" in g or "MDO" in g or "LSMGO" in g


def tank_capacity_matches_active(cap, active: FuelGradesActive) -> bool:
    if cap.grade_group == "LSMGO":
        return active.mgo
    return active.hfo


def slot_matches_active(grade: str, active: FuelGradesActive) -> bool:
    if is_mgo_grade(grade):
        return active.mgo
    if is_hfo_grade(grade):
        return active.hfo
    return False
