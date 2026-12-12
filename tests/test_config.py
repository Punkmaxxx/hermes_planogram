# ruff: noqa: ANN001, ANN201
from planogram.config import Settings


def test_no_dead_load_default():
    assert "default_load_g" not in Settings.model_fields
