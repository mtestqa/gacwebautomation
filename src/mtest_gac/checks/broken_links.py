"""Reusable HTTP link checking for pages opened with Playwright."""

from dataclasses import dataclass
from urllib.parse import urldefrag, urljoin, urlsplit

from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import Page


@dataclass(frozen=True)
class BrokenLink:
    """A web link that returned an error status or could not be requested."""

    url: str
    status: int | None = None
    error: str | None = None


class BrokenLinkChecker:
    """Find broken HTTP(S) links in a page's anchors."""

    def __init__(self, timeout_ms: int = 10_000) -> None:
        if timeout_ms <= 0:
            raise ValueError("timeout_ms must be greater than zero.")
        self.timeout_ms = timeout_ms

    def check_page(self, page: Page) -> list[BrokenLink]:
        """Check each unique web link in the page and return the failures."""
        hrefs: list[str | None] = page.locator("a[href]").evaluate_all(
            "(anchors) => anchors.map((anchor) => anchor.getAttribute('href'))"
        )
        broken_links: list[BrokenLink] = []

        for url in self._unique_http_urls(hrefs, page.url):
            try:
                response = page.request.get(url, timeout=self.timeout_ms)
            except PlaywrightError as error:
                broken_links.append(BrokenLink(url=url, error=str(error)))
                continue

            if response.status >= 400:
                broken_links.append(BrokenLink(url=url, status=response.status))

        return broken_links

    @staticmethod
    def _unique_http_urls(hrefs: list[str | None], base_url: str) -> list[str]:
        urls: list[str] = []
        seen: set[str] = set()

        for href in hrefs:
            if href is None:
                continue
            href = href.strip()
            if not href or href.startswith("#"):
                continue

            url = urldefrag(urljoin(base_url, href)).url
            parsed_url = urlsplit(url)
            if parsed_url.scheme.lower() not in {"http", "https"} or not parsed_url.netloc:
                continue
            if url not in seen:
                seen.add(url)
                urls.append(url)

        return urls
