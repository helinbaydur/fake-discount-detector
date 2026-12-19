
import requests

from src.collector.robots import RobotsChecker
from tests.helpers import FakeResponse, FakeSession

DEFACTO_LIKE_RULES = """
User-agent: *
Disallow: *catalog*
Disallow: *--*
Disallow: *k=*
Disallow: /product/
Disallow: /tr-tr/

User-agent: AdsBot-Google
Disallow:
"""

SITE = "https://www.defacto.com.tr"


def checker_with(robots_answer):
    return RobotsChecker(FakeSession([robots_answer]))


def test_allows_normal_product_page():
    checker = checker_with(FakeResponse(200, DEFACTO_LIKE_RULES))

    assert checker.is_allowed(f"{SITE}/oversize-renk-bloklu-kazak-3564821")


def test_blocks_wildcard_rules():
    checker = checker_with(FakeResponse(200, DEFACTO_LIKE_RULES))

    assert not checker.is_allowed(f"{SITE}/some--product-123")
    assert not checker.is_allowed(f"{SITE}/x?k=1")
    assert not checker.is_allowed(f"{SITE}/kadin-catalog-1")


def test_blocks_path_rules():
    checker = checker_with(FakeResponse(200, DEFACTO_LIKE_RULES))

    assert not checker.is_allowed(f"{SITE}/product/abc")
    assert not checker.is_allowed(f"{SITE}/tr-tr/abc")


def test_downloads_robots_txt_only_once_per_site():
    session = FakeSession([FakeResponse(200, DEFACTO_LIKE_RULES)])
    checker = RobotsChecker(session)

    checker.is_allowed(f"{SITE}/a-1")
    checker.is_allowed(f"{SITE}/b-2")

    assert session.requested_urls == [f"{SITE}/robots.txt"]


def test_missing_robots_txt_allows_everything():
    checker = checker_with(FakeResponse(404))

    assert checker.is_allowed(f"{SITE}/anything")


def test_server_error_allows_nothing():
    checker = checker_with(FakeResponse(503))

    assert not checker.is_allowed(f"{SITE}/anything")


def test_network_error_allows_nothing():
    checker = checker_with(requests.ConnectionError())

    assert not checker.is_allowed(f"{SITE}/anything")