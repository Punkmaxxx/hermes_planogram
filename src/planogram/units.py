"""Depth as capacity. The only place the depth divisor lives."""

from __future__ import annotations

from typing import Literal

Orientation = Literal["front", "side", "top_stack"]

EYE_LO_MM = 1100
EYE_HI_MM = 1450


def extent(orientation: str, width_mm: int, depth_mm: int) -> int:
    """Shelf width consumed by one unit.

    Side-on trades the depth into the width; top_stack keeps the front footprint
    because those units stack upward, and stack is counted separately.
    """
    return depth_mm if orientation == "side" else width_mm


def depth_used(orientation: str, width_mm: int, depth_mm: int) -> int:
    """Shelf depth consumed by one unit."""
    if orientation == "side":
        return width_mm
    if orientation == "top_stack":
        return 0  # stacked above the shelf line: one deep by definition
    return depth_mm

def units_deep(usable_depth_mm: int, depth_used_mm: int, orientation: str = "front") -> int:
    """Whole units front to back. Zero means the shelf is too shallow."""
    if orientation == "top_stack":
        return 1
    if depth_used_mm <= 0:
        return 0
    return usable_depth_mm // depth_used_mm

def total_units(facings: int, deep: int, stack: int) -> int:
    return facings * deep * stack


def in_eye_band(elevation_mm: int) -> bool:
    return EYE_LO_MM <= elevation_mm <= EYE_HI_MM
    
    
def inch(mm: int) -> str:
    """Display helper: millimetres as inches, one decimal."""
    return f"{mm / 25.4:.1f}in"


def mass(g: int) -> str:
    """Display helper: grams as ounces, pounds once past a pound."""
    if g >= 453.59237:
        return f"{g / 453.59237:.2f}lb"
    return f"{g / 28.349523125:.1f}oz"    
