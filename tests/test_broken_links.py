"""Unit tests for reusable broken-link checking."""

from types import SimpleNamespace
from unittest.mock import Mock

from playwright.sync_api import Error as PlaywrightError

from mtest_gac.checks.broken_links import BrokenLinkChecker, BrokenLink


def _page_with_links(hrefs: list[str | None]) -> Mock:
    page = Mock()
    page.url = "https://example.test/gallery/"
    page.locator.return_value.evaluate_all.return_value = hrefs
    return page


def test_check_page_deduplicates_http_links_and_reports_error_statuses() -> None:
    """Unit: Deduplicate web links and report HTTP error statuses."""
    page = _page_with_links(
        [
            "/healthy",
            "/missing#details",
            "/server-error",
            "https://example.test/healthy#top",
            "#section",
            "mailto:help@example.test",
            "javascript:void(0)",
            " ",
            None,
        ]
    )
    responses = {
        "https://example.test/healthy": 200,
        "https://example.test/missing": 404,
        "https://example.test/server-error": 503,
    }
    calls: list[tuple[str, int]] = []

    def get_response(url: str, *, timeout: int) -> SimpleNamespace:
        calls.append((url, timeout))
        return SimpleNamespace(status=responses[url])

    page.request.get.side_effect = get_response

    broken_links = BrokenLinkChecker(timeout_ms=2_500).check_page(page)

    assert broken_links == [
        BrokenLink(url="https://example.test/missing", status=404),
        BrokenLink(url="https://example.test/server-error", status=503),
    ]
    assert calls == [
        ("https://example.test/healthy", 2_500),
        ("https://example.test/missing", 2_500),
        ("https://example.test/server-error", 2_500),
    ]


def test_check_page_reports_request_errors() -> None:
    """Unit: Report request failures as broken links."""
    page = _page_with_links(["/unreachable"])
    page.request.get.side_effect = PlaywrightError("connection refused")

    broken_links = BrokenLinkChecker().check_page(page)

    assert len(broken_links) == 1
    assert broken_links[0].url == "https://example.test/unreachable"
    assert broken_links[0].status is None
    assert broken_links[0].error == "connection refused"
