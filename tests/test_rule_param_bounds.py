# ruff: noqa: ANN001, ANN201
def test_eye_level_accepts_a_velocity_above_100(client):
    r = client.post("/api/v1/rules",
                    json={"kind": "eye_level", "severity": "soft", "param": 500})
    assert r.status_code == 201, r.text
    assert r.json()["param"] == 500


def test_facings_rule_still_capped_at_six(client):
    r = client.post("/api/v1/rules", json={"kind": "max_facings", "param": 7})
    assert r.status_code == 422
    assert r.json()["code"] == "validation_error"


def test_eye_level_upper_bound_is_enforced(client):
    r = client.post("/api/v1/rules", json={"kind": "eye_level", "param": 100_001})
    assert r.status_code == 422


def test_defaults_are_in_bounds():
    from planogram.rules import DEFAULTS
    from planogram.schemas import _PARAM_BOUNDS

    for kind, value in DEFAULTS.items():
        lo, hi = _PARAM_BOUNDS[kind]
        assert lo <= value <= hi, f"default {kind}={value} outside {lo}..{hi}"
