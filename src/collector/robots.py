
import logging
from urllib.parse import urlsplit

import requests
from protego import Protego

from src import config

logger = logging.getLogger(__name__)


BOT_NAME = "FakeDiscountDetector"


ALLOW_ALL = Protego.parse("")
DISALLOW_ALL = Protego.parse("User-agent: *\nDisallow: /")


class RobotsChecker:

    def __init__(self, session):
        self.session = session
        self.rules_by_site = {}

    def is_allowed(self, url):
        site = self.site_of(url)

        if site not in self.rules_by_site:
            self.rules_by_site[site] = self.load_rules(site)

        return self.rules_by_site[site].can_fetch(url, BOT_NAME)

    def load_rules(self, site):
        robots_url = f"{site}/robots.txt"

        try:
            response = self.session.get(robots_url, timeout=config.REQUEST_TIMEOUT)
        except requests.RequestException as error:
            logger.warning("Could not download %s: %s. Allowing nothing.", robots_url, error)
            return DISALLOW_ALL

        status = response.status_code

        if status == 200:
            return Protego.parse(response.text)

        if 400 <= status < 500:
            logger.info("%s returned %s. No rules, everything allowed.", robots_url, status)
            return ALLOW_ALL

        logger.warning("%s returned %s. Allowing nothing.", robots_url, status)
        return DISALLOW_ALL

    @staticmethod
    def site_of(url):
        parts = urlsplit(url)
        return f"{parts.scheme}://{parts.netloc}"