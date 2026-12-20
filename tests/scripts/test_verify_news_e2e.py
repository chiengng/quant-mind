import unittest

from quantmind.preprocess._news_types import NewsFailure
from quantmind.preprocess.pr_newswire import PRNewswireDiscovery
from scripts.verify_news_e2e import _is_transient_provider_outage


def _discovery(status: int, *, page_count: int = 0) -> PRNewswireDiscovery:
    failure = NewsFailure(
        source="pr-newswire",
        stage="discovery_fetch",
        source_url="https://www.prnewswire.com/news-releases/news-releases-list/",
        item_id=None,
        error_type="http_status",
        message=f"Client error '{status} Test status'",
    )
    return PRNewswireDiscovery(
        observations=(),
        failures=(failure,),
        page_count=page_count,
        complete=False,
    )


class TransientProviderOutageTests(unittest.TestCase):
    def test_treats_provider_blocks_and_server_errors_as_unavailable(self):
        for status in (403, 429, 500, 502, 503, 504):
            with self.subTest(status=status):
                self.assertTrue(
                    _is_transient_provider_outage(_discovery(status))
                )

    def test_does_not_hide_client_or_parser_errors(self):
        self.assertFalse(_is_transient_provider_outage(_discovery(400)))
        self.assertFalse(_is_transient_provider_outage(_discovery(404)))

    def test_does_not_hide_failures_after_partial_discovery(self):
        self.assertFalse(
            _is_transient_provider_outage(_discovery(503, page_count=1))
        )


if __name__ == "__main__":
    unittest.main()
