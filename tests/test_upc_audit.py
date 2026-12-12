# ruff: noqa: ANN001, ANN201
import importlib.util
import types
from pathlib import Path


def _mod() -> types.ModuleType:
    p = Path(__file__).resolve().parents[1] / "ops" / "109_upc_audit.py"
    spec = importlib.util.spec_from_file_location("upc_audit", p)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_check_digit_matches_known_values():
    m = _mod()
    assert m.check_digit("04256300162") == "9"
    assert m.check_digit("04256300020") == "2"
    assert m.check_digit("9638507") == "4"
