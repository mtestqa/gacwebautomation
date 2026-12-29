"""Page object for the Google Arts & Culture home page."""

from playwright.sync_api import Page, Response


class ArtsCultureHomePage:
    """Navigation and page-level access for the site's home page."""

    url = "https://artsandculture.google.com/"

    def __init__(self, page: Page) -> None:
        self.page = page

    def open(self) -> Response | None:
        """Navigate to the home page and return its main-frame response."""
        return self.page.goto(self.url, wait_until="domcontentloaded")

    def click_primary_navigation(self, name: str) -> None:
        """Open an item in the site's primary navigation."""
        self.page.get_by_role("button", name="Menu", exact=True).last.click()
        self.page.get_by_role("navigation").get_by_role(
            "link", name=name, exact=True
        ).click()

    def search_for(self, query: str) -> None:
        """Submit a query through the site's search control."""
        self.page.get_by_role("button", name="Search", exact=True).click()
        self.page.get_by_placeholder("Search", exact=True).fill(query)
        self.page.get_by_role(
            "button", name="Show the results of your search", exact=True
        ).click()

