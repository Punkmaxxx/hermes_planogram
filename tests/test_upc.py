# ruff: noqa: ANN001, ANN002, ANN003, ANN201, E501, E701, E702
import pytest

from planogram.upc import Parsed, gtin_check, is_valid, parse, with_check


@pytest.mark.parametrize(
    ("body", "check"),
    [("04256300162", "9"), ("04256300020", "2"), ("03600029145", "2"),
     ("9638507", "4")],
)
def test_gtin_check(body, check):
    assert gtin_check(body) == check


def test_gtin_check_rejects_non_digits():
    with pytest.raises(ValueError):
        gtin_check("04256X")


def test_eleven_digits_gets_its_check_appended():
    parsed = parse("04256301877")
    assert parsed == Parsed("042563018771", valid=False, corrected=False, indicator=False)


def test_valid_upc_round_trips():
    assert parse("036000291452").valid is True


def test_wrong_check_digit_is_corrected_and_flagged():
    parsed = parse("042563001626")
    assert parsed is not None
    assert parsed.value == "042563001629"
    assert parsed.corrected is True
    assert parsed.valid is False


def test_case_indicator_is_stripped():
    parsed = parse("10042563001626")
    assert parsed is not None
    assert parsed.indicator is True
    assert parsed.value == "042563001629"


def test_leading_zero_ean13_becomes_upc_a():
    assert parse("0042563001626").value == "042563001629"


def test_ean8_is_kept():
    assert parse("96385074").valid is True
    assert parse("96385075").corrected is True


def test_indicator_nine_is_rejected():
    assert parse("924256301877124") is None


def test_case_indicator_two_is_accepted():
    parsed = parse("20042563016269")
    assert parsed is not None
    assert parsed.indicator is True and parsed.valid is True


def test_indicator_zero_is_stripped_too():
    parsed = parse("00042563018771")
    assert parsed is not None and parsed.indicator is True


@pytest.mark.parametrize("raw", ["", "   ", "abc", "1234"])
def test_unusable_values(raw):
    assert parse(raw) is None


def test_is_valid_requires_a_real_check_digit():
    assert is_valid("036000291452") is True
    assert is_valid("036000291453") is False
    assert is_valid("04256301877") is False


def test_with_check_matches_parse():
    assert with_check("04256301877") == parse("04256301877").value


def test_valid_gtin14_passes_and_yields_the_unit_code():
    parsed = parse("10042563018211")
    assert parsed == Parsed("042563018214", valid=True, corrected=False, indicator=True)


def test_gtin14_with_bad_check_digit_is_flagged():
    parsed = parse("10042563018219")
    assert parsed is not None
    assert parsed.valid is False and parsed.corrected is True


def test_gtin14_indicator_zero_keeps_the_unit_check():
    parsed = parse("00042563018214")
    assert parsed is not None
    assert parsed.value == "042563018214" and parsed.valid is True
