
class FakeResponse:

    def __init__(self, status_code, text=""):
        self.status_code = status_code
        self.text = text


class FakeSession:

    def __init__(self, answers):
        self.answers = list(answers)
        self.requested_urls = []
        self.headers = {}

    def get(self, url, timeout):
        self.requested_urls.append(url)
        answer = self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer


def make_page(product_json):

    return (
        "<html><body>"
        "<script>var currencyRateRaw = \"1\";</script>"
        f"<script>window.GOOGLE_TAG_PARAMS_DATA={{a:1}};window.VIEWED_PRODUCT={product_json};</script>"
        "</body></html>"
    )