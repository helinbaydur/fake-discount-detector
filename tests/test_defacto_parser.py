import logging
from datetime import datetime
from decimal import Decimal
from pathlib import Path

import pytest

from src.parsers.defacto import ParseError, parse_product_page
from tests.helpers import make_page

FIXTURES = Path("tests/fixtures/defacto")


def test_campaign_discount():
    html = make_page(
        '{"ProductVariantIndex": 111, "ProductPriceInclTax": 500.00,'
        ' "ProductVariantDiscountedPriceInclTax": 500.00, "TotalProductStock": 3,'
        ' "CampaignBadge": {"DiscountPrice": 450.00, "StartDate": "2026-11-28T08:50:00"}}'
    )

    result = parse_product_page(html, 111)

    assert result.price == Decimal("450.00")
    assert result.displayed_original_price == Decimal("500.00")
    assert result.campaign_start == datetime(2026, 11, 28, 8, 50)
    assert result.in_stock is True


def test_no_discount():
    html = make_page(
        '{"ProductVariantIndex": 222, "ProductPriceInclTax": 300.00,'
        ' "ProductVariantDiscountedPriceInclTax": 300.00, "TotalProductStock": 0,'
        ' "CampaignBadge": null}'
    )

    result = parse_product_page(html, "222")

    assert result.price == Decimal("300.00")
    assert result.displayed_original_price is None
    assert result.campaign_start is None
    assert result.in_stock is False


def test_product_level_discount_logs_a_warning(caplog):
    html = make_page(
        '{"ProductVariantIndex": 333, "ProductPriceInclTax": 100.00,'
        ' "ProductVariantDiscountedPriceInclTax": 80.00, "TotalProductStock": 1,'
        ' "CampaignBadge": null}'
    )

    with caplog.at_level(logging.WARNING):
        result = parse_product_page(html, 333)

    assert result.price == Decimal("80.00")
    assert result.displayed_original_price == Decimal("100.00")
    assert "Unexpected case" in caplog.text


def test_wrong_product_raises_error():
    html = make_page('{"ProductVariantIndex": 444, "ProductPriceInclTax": 100.00}')

    with pytest.raises(ParseError, match="expected 999"):
        parse_product_page(html, 999)


def test_missing_price_raises_error():
    html = make_page('{"ProductVariantIndex": 555}')

    with pytest.raises(ParseError, match="ProductPriceInclTax"):
        parse_product_page(html, 555)


def test_page_without_data_raises_error():
    with pytest.raises(ParseError, match="not found"):
        parse_product_page("<html><body>No data here</body></html>", 1)


def test_invalid_json_raises_error():
    html = "<script>window.VIEWED_PRODUCT={not valid json};</script>"

    with pytest.raises(ParseError, match="not valid JSON"):
        parse_product_page(html, 1)


def read_fixture(name):
    path = FIXTURES / name
    if not path.exists():
        pytest.skip(f"Fixture not found: {path}")
    return path.read_text(encoding="utf-8")


def test_real_page_with_campaign():
    html = read_fixture("campaign_discount_3499352.html")

    result = parse_product_page(html, 3499352)

    assert result.price == Decimal("3149.99")
    assert result.displayed_original_price == Decimal("3499.99")
    assert result.campaign_start == datetime(2026, 11, 28, 8, 50)


def test_real_page_without_discount():
    html = read_fixture("no_discount_3564821.html")

    result = parse_product_page(html, 3564821)

    assert result.price == Decimal("1299.99")
    assert result.displayed_original_price is None
    assert result.campaign_start is None