
import logging
import time

import requests

from src import config

logger = logging.getLogger(__name__)


class FetchError(Exception):
    pass



class BlockedError(FetchError):
    pass



class NotFoundError(FetchError):
    pass



def create_session():

    session = requests.Session()
    session.headers.update({"User-Agent": config.USER_AGENT})
    return session


def fetch_page(session, url):

    for attempt in range(1, config.RETRY_COUNT + 1):
        try:
            response = session.get(url, timeout=config.REQUEST_TIMEOUT)
        except (requests.Timeout, requests.ConnectionError) as error:
            logger.warning("Attempt %s for %s failed: %s", attempt, url, error)
            wait_before_retry(attempt)
            continue

        status = response.status_code

        if status == 200:
            return response.text

        if status in (403, 429):
            raise BlockedError(f"Blocked with status {status}: {url}")

        if status == 404:
            raise NotFoundError(f"Page not found: {url}")

        if 500 <= status < 600:
            logger.warning("Attempt %s for %s: server error %s", attempt, url, status)
            wait_before_retry(attempt)
            continue

        raise FetchError(f"Unexpected status {status}: {url}")

    raise FetchError(f"Gave up after {config.RETRY_COUNT} attempts: {url}")


def wait_before_retry(attempt):

    if attempt < config.RETRY_COUNT:
        delay = config.RETRY_BASE_DELAY * 2 ** (attempt - 1)
        time.sleep(delay)


if __name__ == "__main__":

    from src.parsers.defacto import parse_product_page

    logging.basicConfig(level=logging.INFO)

    test_url = (
        "https://www.defacto.com.tr/"
        "overshirt-fit-kapusonlu-kruvaze-dugmeli-kase-kaban-3499352"
    )

    session = create_session()
    html = fetch_page(session, test_url)
    print(f"Downloaded {len(html)} characters")
    print(parse_product_page(html, 3499352))