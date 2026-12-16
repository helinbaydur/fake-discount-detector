
import json
import logging
import re
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

from bs4 import BeautifulSoup

logger = logging.getLogger(__name__)

DATA_VARIABLE_PATTERN = re.compile(r"window\.VIEWED_PRODUCT\s*=\s*")


class ParseError(Exception):
    pass


@dataclass
class ParsedProduct:

    variant_id: int
    price: Decimal
    displayed_original_price: Decimal | None
    in_stock: bool
    campaign_start: datetime | None


def find_product_data(html):

    soup = BeautifulSoup(html, "html.parser")

    for script in soup.find_all("script"):
        content = script.string or ""
        match = DATA_VARIABLE_PATTERN.search(content)
        if match is None:
            continue

        decoder = json.JSONDecoder(parse_float=Decimal)
        try:
            data, _ = decoder.raw_decode(content, match.end())
        except json.JSONDecodeError as error:
            raise ParseError(f"VIEWED_PRODUCT is not valid JSON: {error}") from error

        if not isinstance(data, dict):
            raise ParseError("VIEWED_PRODUCT is not a JSON object.")

        return data

    raise ParseError("VIEWED_PRODUCT was not found in the page.")


def parse_product_page(html, expected_variant_id):

    data = find_product_data(html)


    variant_id = data.get("ProductVariantIndex")
    if variant_id != int(expected_variant_id):
        raise ParseError(
            f"Page is for variant {variant_id}, expected {expected_variant_id}."
        )


    regular_price = data.get("ProductPriceInclTax")
    if regular_price is None:
        raise ParseError("ProductPriceInclTax is missing.")

    product_discounted_price = data.get("ProductVariantDiscountedPriceInclTax")
    campaign = data.get("CampaignBadge")


    if campaign is not None:

        campaign_price = campaign.get("DiscountPrice")
        if campaign_price is None:
            raise ParseError("CampaignBadge has no DiscountPrice.")

        price = campaign_price
        displayed_original_price = regular_price
        campaign_start = parse_date(campaign.get("StartDate"))

    elif product_discounted_price is not None and product_discounted_price < regular_price:
        logger.warning(
            "Unexpected case: product-level discount without a campaign "
            "(variant %s). Save this page as a new fixture.",
            variant_id,
        )
        price = product_discounted_price
        displayed_original_price = regular_price
        campaign_start = None

    else:
        price = regular_price
        displayed_original_price = None
        campaign_start = None


    stock = data.get("TotalProductStock") or 0

    return ParsedProduct(
        variant_id=variant_id,
        price=price,
        displayed_original_price=displayed_original_price,
        in_stock=stock > 0,
        campaign_start=campaign_start,
    )


def parse_date(value):

    if not value:
        return None
    try:
        return datetime.fromisoformat(value)
    except ValueError as error:
        raise ParseError(f"Invalid date: {value!r}") from error


if __name__ == "__main__":
    fixtures = [
        ("tests/fixtures/defacto/campaign_discount_3499352.html", 3499352),
        ("tests/fixtures/defacto/no_discount_3564821.html", 3564821),
    ]

    for path, variant in fixtures:
        with open(path, encoding="utf-8") as file:
            print(path)
            print(parse_product_page(file.read(), variant))
            print()