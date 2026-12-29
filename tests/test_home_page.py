"""Smoke tests for the Google Arts & Culture home page."""

import re

import pytest
from playwright.sync_api import Page, expect

from mtest_gac.pages.arts_culture_home_page import ArtsCultureHomePage


@pytest.mark.p0
def test_home_page_loads(page: Page) -> None:
    """P0: Homepage responds successfully and has its expected title."""
    home_page = ArtsCultureHomePage(page)

    response = home_page.open()

    assert response is not None, "Home page navigation returned no HTTP response."
    assert response.status == 200
    expect(page).to_have_title(re.compile(r"Google Arts & Culture", re.IGNORECASE))

