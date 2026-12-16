
import json
import re

from bs4 import BeautifulSoup

FIXTURES = [
    "tests/fixtures/defacto/campaign_discount_3499352.html",
    "tests/fixtures/defacto/no_discount_3564821.html",
]
DATA_VARIABLE = "VIEWED_PRODUCT"
FIELDS_TO_COMPARE = [
    "ProductVariantIndex",
    "ProductVariantColorName",
    "ProductPriceInclTax",
    "ProductVariantDiscountedPriceInclTax",
    "DiscountSalePrice",
    "ProductInstallmentPriceInclTax",
    "ProductVariantDiscountedInstallmentPriceInclTax",
    "TotalProductStock",
    "CampaignBadge",
    "CachedAtUtc",
]

ASSIGNMENT_PATTERN = re.compile(r"(?:var\s+|window\.)([A-Za-z_][A-Za-z0-9_]*)\s*=")


def list_assignments(content):

    matches = list(ASSIGNMENT_PATTERN.finditer(content))
    assignments = []

    for i, match in enumerate(matches):
        name = match.group(1)
        value_start = match.end()

        if i + 1 < len(matches):
            value_end = matches[i + 1].start()
        else:
            value_end = len(content)

        value = content[value_start:value_end].strip()
        assignments.append((name, value))

    return assignments


def load_product_data(path):

    with open(path, encoding="utf-8") as file:
        html = file.read()

    soup = BeautifulSoup(html, "html.parser")

    for script in soup.find_all("script"):
        content = script.string or ""
        for name, value in list_assignments(content):
            if name == DATA_VARIABLE:
                return json.loads(value.rstrip(";").strip())

    return None


def main():
    for path in FIXTURES:
        print(f"=== {path} ===")

        data = load_product_data(path)
        if data is None:
            print(f"{DATA_VARIABLE} not found.")
            print()
            continue

        for field in FIELDS_TO_COMPARE:
            value = data.get(field, "<missing>")
            print(f"  {field}: {value!r}")

        print()


if __name__ == "__main__":
    main()