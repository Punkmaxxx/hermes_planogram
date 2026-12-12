# ruff: noqa: ANN001, ANN201
import inspect
from pathlib import Path

from planogram import errors

SRC = Path(errors.__file__).resolve().parent


def test_every_registered_code_has_a_raise_site():
    missing = []
    for name, cls in inspect.getmembers(errors, inspect.isclass):
        code = getattr(cls, "code", None)
        if cls.__module__ != errors.__name__ or not code or code == "INTERNAL":
            continue
        if not any(f"{name}(" in q.read_text(encoding="utf-8")
                   for q in SRC.rglob("*.py") if q != Path(errors.__file__)):
            missing.append(f"{name} ({code})")
    assert missing == [], f"registered but never raised: {missing}"
