# ADR 0002 — Depth is capacity, not geometry

Status: accepted

The view is a flat elevation. Depth exists only to derive how many units fit
front to back: `floor(usable_depth / depth_used)`. It is computed, never stored,
so a depth correction instantly restates every affected unit count.

Consequence: no 3D renderer, no perspective, and `units_deep == 0` is a hard
placement failure rather than a visual artefact.
