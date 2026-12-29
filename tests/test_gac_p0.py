"""P0 smoke scenarios for essential Google Arts & Culture journeys."""

import re

import pytest
from playwright.sync_api import Page, expect

from mtest_gac.pages.arts_culture_home_page import ArtsCultureHomePage


@pytest.mark.p0
def test_primary_navigation_opens_explore(page: Page) -> None:
    """P0: Primary navigation opens Explore and displays its categories."""
    home_page = ArtsCultureHomePage(page)
    home_page.open()

    home_page.click_primary_navigation("Explore")

    expect(page).to_have_url(
        re.compile(r"https://artsandculture\.google\.com/explore$")
    )
    expect(
        page.get_by_role("heading", name="Categories", exact=True)
    ).to_be_visible()


@pytest.mark.p0
def test_search_returns_matching_artist_results(page: Page) -> None:
    """P0: Search returns the Vincent van Gogh artist result."""
    home_page = ArtsCultureHomePage(page)
    home_page.open()

    home_page.search_for("Vincent van Gogh")

    expect(page).to_have_url(
        re.compile(
            r"https://artsandculture\.google\.com/search\?q="
            r"Vincent(?:%20|\+)van(?:%20|\+)Gogh"
        )
    )
    expect(
        page.get_by_text('Topics about "Vincent van Gogh"', exact=True)
    ).to_be_visible()
    expect(
        page.get_by_role("link", name="Artist Vincent van Gogh", exact=True)
    ).to_be_visible()
