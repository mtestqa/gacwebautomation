"""P1 smoke scenarios for additional Google Arts & Culture sections."""

import re

import pytest
from playwright.sync_api import Page, expect

from mtest_gac.pages.arts_culture_home_page import ArtsCultureHomePage


@pytest.mark.p1
def test_primary_navigation_opens_play(page: Page) -> None:
    """P1: Primary navigation opens Play and shows its games."""
    home_page = ArtsCultureHomePage(page)
    home_page.open()

    home_page.click_primary_navigation("Play")

    expect(page).to_have_url(
        re.compile(r"https://artsandculture\.google\.com/play$")
    )
    expect(
        page.get_by_role("heading", name="All games", exact=True)
    ).to_be_visible()


@pytest.mark.p1
def test_explore_opens_artist_directory(page: Page) -> None:
    """P1: Explore lets visitors browse the Artists directory."""
    home_page = ArtsCultureHomePage(page)
    home_page.open()
    home_page.click_primary_navigation("Explore")

    artist_category = page.locator('a[href="/category/artist"]').filter(
        has_text=re.compile(r"\d[\d,]*\s+artists", re.IGNORECASE)
    )
    artist_category.click()

    expect(page).to_have_url(
        re.compile(r"https://artsandculture\.google\.com/category/artist$")
    )
    expect(page.get_by_role("heading", name="Artists", exact=True)).to_be_visible()


@pytest.mark.p1
def test_search_opens_artist_detail(page: Page) -> None:
    """P1: Search results open Vincent van Gogh's artist page."""
    home_page = ArtsCultureHomePage(page)
    home_page.open()
    home_page.search_for("Vincent van Gogh")

    page.get_by_role("link", name="Artist Vincent van Gogh", exact=True).click()

    expect(page).to_have_url(
        re.compile(
            r"https://artsandculture\.google\.com/entity/vincent-van-gogh/m07_m2$"
        )
    )
    expect(
        page.get_by_role("heading", name="Vincent van Gogh", exact=True)
    ).to_be_visible()
