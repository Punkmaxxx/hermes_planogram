# ADR 0001 — Modular monolith, pure domain

Status: accepted

Geometry, unit maths, rules and auto-fill are pure functions over a snapshot.
Dependencies point inward: api -> repo -> domain. `geometry`, `units`, `rules`
and `autofill` import no FastAPI, no ORM, no clock, no network.

Consequence: the domain is testable without a database, and any I/O stays at
the edge. Splitting services later is cheap because the seams are imports.
