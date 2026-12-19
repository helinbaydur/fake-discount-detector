
import pytest
import requests

from src import config
from src.collector.fetcher import (
    BlockedError,
    FetchError,
    NotFoundError,
    create_session,
    fetch_page,
)
from tests.helpers import FakeResponse, FakeSession

URL = "https://www.example.com/product-1"


@pytest.fixture(autouse=True)
def no_waiting(monkeypatch):
    monkeypatch.setattr(config, "RETRY_BASE_DELAY", 0)


def test_returns_html_on_success():
    session = FakeSession([FakeResponse(200, "<html>ok</html>")])

    assert fetch_page(session, URL) == "<html>ok</html>"


def test_retries_after_server_error():
    session = FakeSession([FakeResponse(503), FakeResponse(200, "<html>ok</html>")])

    assert fetch_page(session, URL) == "<html>ok</html>"
    assert len(session.requested_urls) == 2


def test_retries_after_timeout():
    session = FakeSession([requests.Timeout(), FakeResponse(200, "<html>ok</html>")])

    assert fetch_page(session, URL) == "<html>ok</html>"


@pytest.mark.parametrize("status", [403, 429])
def test_stops_immediately_when_blocked(status):
    session = FakeSession([FakeResponse(status)])

    with pytest.raises(BlockedError):
        fetch_page(session, URL)

    assert len(session.requested_urls) == 1


def test_not_found():
    session = FakeSession([FakeResponse(404)])

    with pytest.raises(NotFoundError):
        fetch_page(session, URL)


def test_gives_up_after_all_retries():
    session = FakeSession([FakeResponse(500)] * config.RETRY_COUNT)

    with pytest.raises(FetchError, match="Gave up"):
        fetch_page(session, URL)

    assert len(session.requested_urls) == config.RETRY_COUNT


def test_session_sends_our_user_agent():
    session = create_session()

    assert session.headers["User-Agent"] == config.USER_AGENT