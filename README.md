# Mtest Labs Google Arts & Culture automation

Mtest Labs AI-assisted Python Playwright automation framework for Google Arts
& Culture web and mobile browser testing.

This project is the starting point for a reusable Python, Playwright, and
pytest test framework. Tests live in `tests/`; reusable page interactions live
in `src/mtest_gac/pages/`.

## Set up

Use Python 3.11 or newer. From this folder, create and activate a virtual
environment, then install the project and its dependencies:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e .
python -m playwright install chromium firefox webkit
```

In VS Code, select `.venv/bin/python` as the workspace interpreter.

## Prioritized GAC smoke coverage

The initial read-only scenario set is:

**P0**
- Home page responds successfully and has the expected title.
- Primary navigation opens Explore and displays its categories.
- Search for Vincent van Gogh displays the matching artist result.

**P1**
- Primary navigation opens Play and displays the games section.
- Explore navigation opens the Artists directory.
- Search results open the Vincent van Gogh artist detail page.

Run each priority group independently:

```bash
python -m pytest -m p0
python -m pytest -m p1
```

The default browser is Chromium. Each test run creates a self-contained HTML
report at `report.html` and a linked detail page for each test in
`report-details/`. The report lists each scenario and links to a page with the
result, error details, screenshot, browser, device profile, viewport, and user
agent. Trace ZIP files are disabled.

Run a priority group in all three desktop browser engines:

```bash
python -m pytest -m p0 --browser chromium --browser firefox --browser webkit
python -m pytest -m p1 --browser chromium --browser firefox --browser webkit
```

Run all tests, including the offline unit tests:

```bash
python -m pytest
```

To run only the offline unit tests for the broken-link checker:

```bash
python -m pytest tests/test_broken_links.py
```

## Scheduled test email (no SMTP)

The GitHub Actions workflow in `.github/workflows/daily-tests-email.yml` runs
the suite daily at 08:00 GMT and can also be started manually. It emails the
self-contained `report.html` and the per-test HTML detail pages to
`kishore@mtestlabs.com` and `knuvvula@google.com`. The workflow also stores
the report files as a downloadable GitHub Actions artifact for 30 days.

Email is sent through the Resend API; no SMTP server or password is used.
Before the workflow can send:

1. Add `mtestlabs.com` to a Resend account and verify it by adding the DNS
   records Resend provides. Do not remove existing mail DNS records; follow
   Resend's instructions if an SPF record already exists.
2. Create a Resend API key with permission to send email.
3. In the GitHub repository, add that key under **Settings → Secrets and
   variables → Actions → New repository secret**, named `RESEND_API_KEY`.
4. Ensure the workflow file is on the repository's default branch. GitHub
   scheduled workflows run from that branch.

The email includes the run summary and attaches the report and detail pages as
HTML files (not trace ZIPs). Save all attachments into one folder to keep the
report's links to its detail pages working. To validate the sender script
without sending an email, run it with generated report files and
`--dry-run`.

To run using Android- or iOS-style mobile browser emulation:

```bash
python -m pytest --browser chromium --device="Pixel 7"
python -m pytest --browser webkit --device="iPhone 13"
```

These are emulated browser contexts, not physical phones or full mobile
operating-system simulators. The device profile supplies settings such as
viewport size, touch support, and user agent.

## Reusable broken-link checker

`BrokenLinkChecker` reads links from a Playwright page, resolves relative URLs,
removes fragments, and checks each unique HTTP or HTTPS URL with a GET request.
It ignores non-web links such as `mailto:` and `javascript:`. HTTP responses
with status 400 or above and request errors are returned as broken links.

```python
from mtest_gac.checks.broken_links import BrokenLinkChecker

broken_links = BrokenLinkChecker(timeout_ms=10_000).check_page(page)
assert not broken_links, "\n".join(
    f"{link.url}: {link.status or link.error}" for link in broken_links
)
```

The checker requests links sequentially to avoid sending a burst of traffic to
the target site. Its timeout can be adjusted when constructing the checker.

