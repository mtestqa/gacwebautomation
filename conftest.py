"""Pytest hooks for detailed, linked HTML test reports."""

from base64 import b64encode
from dataclasses import dataclass
from hashlib import sha256
from html import escape
import os
from pathlib import Path
import platform
import re
import sys

import pytest
from playwright.sync_api import Error as PlaywrightError
from pytest_html import extras


@dataclass(slots=True)
class TestDetail:
    scenario: str
    result: str
    node_id: str
    browser: str
    device: str
    viewport: str
    user_agent: str
    error_message: str
    screenshot_data: str | None = None
    screenshot_error: str | None = None


_test_details: dict[str, TestDetail] = {}
_report_path: Path | None = None
_details_directory: Path | None = None


def _detail_filename(node_id: str) -> str:
    readable_id = re.sub(r"[^A-Za-z0-9._-]+", "-", node_id).strip("-")
    suffix = sha256(node_id.encode("utf-8")).hexdigest()[:10]
    return f"{readable_id[:80]}-{suffix}.html"


def _detail_path(node_id: str) -> Path | None:
    if _details_directory is None:
        return None
    return _details_directory / _detail_filename(node_id)


def _render_detail_page(detail: TestDetail) -> str:
    screenshot_section = (
        f'<img alt="Full-page test screenshot" '
        f'src="data:image/png;base64,{detail.screenshot_data}">'
        if detail.screenshot_data
        else "<p>No screenshot was captured.</p>"
    )
    screenshot_error = (
        f"<p>Screenshot capture error: {escape(detail.screenshot_error)}</p>"
        if detail.screenshot_error
        else ""
    )
    error_message = escape(detail.error_message) or "No error message."
    back_link = ""
    if _report_path is not None and _details_directory is not None:
        report_relative_path = Path(
            os.path.relpath(_report_path, start=_details_directory)
        ).as_posix()
        back_link = (
            f'<p><a href="{escape(report_relative_path, quote=True)}">'
            "Back to test report</a></p>"
        )

    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{escape(detail.scenario)}</title>
  <style>
    body {{ font: 16px system-ui, sans-serif; margin: 2rem auto; max-width: 70rem; padding: 0 1rem; }}
    table {{ border-collapse: collapse; margin: 1rem 0; }}
    th, td {{ border: 1px solid #bbb; padding: .5rem .75rem; text-align: left; }}
    pre {{ background: #f5f5f5; overflow-wrap: anywhere; padding: 1rem; white-space: pre-wrap; }}
    img {{ height: auto; max-width: 100%; }}
  </style>
</head>
<body>
  {back_link}
  <h1>{escape(detail.scenario)}</h1>
  <table>
    <tr><th>Result</th><td>{escape(detail.result)}</td></tr>
    <tr><th>Test</th><td>{escape(detail.node_id)}</td></tr>
    <tr><th>Browser</th><td>{escape(detail.browser)}</td></tr>
    <tr><th>Device profile</th><td>{escape(detail.device)}</td></tr>
    <tr><th>Viewport</th><td>{escape(detail.viewport)}</td></tr>
    <tr><th>User agent</th><td>{escape(detail.user_agent)}</td></tr>
    <tr><th>Python</th><td>{escape(sys.version.split()[0])}</td></tr>
    <tr><th>Platform</th><td>{escape(platform.platform())}</td></tr>
  </table>
  <h2>Error details</h2>
  <pre>{error_message}</pre>
  <h2>Screenshot</h2>
  {screenshot_error}
  {screenshot_section}
</body>
</html>
"""


def pytest_configure(config: pytest.Config) -> None:
    global _report_path, _details_directory

    _test_details.clear()
    _report_path = None
    _details_directory = None
    html_path = config.getoption("htmlpath")
    if html_path:
        _report_path = Path(os.path.expandvars(html_path)).expanduser()
        if not _report_path.is_absolute():
            _report_path = Path.cwd() / _report_path
        _details_directory = _report_path.with_name(
            f"{_report_path.stem}-details"
        )


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item: pytest.Item, call: pytest.CallInfo[object]):
    outcome = yield
    report = outcome.get_result()
    description = item.function.__doc__ or item.originalname
    scenario = " ".join(description.split())
    report.user_properties.append(("scenario", scenario))

    if report.when != "call" and not report.failed and not report.skipped:
        return

    previous_detail = _test_details.get(report.nodeid)
    if report.when != "call" and previous_detail is not None:
        previous_detail.result = report.outcome.upper()
        if report.failed:
            previous_detail.error_message = "\n\n".join(
                filter(None, (previous_detail.error_message, report.longreprtext))
            )
        return

    callspec = getattr(item, "callspec", None)
    parameters = getattr(callspec, "params", {})
    browser = str(parameters.get("browser_name", "Not applicable"))
    device = item.config.getoption("--device") or "Not applicable"
    page = item.funcargs.get("page")

    detail = TestDetail(
        scenario=scenario,
        result=report.outcome.upper(),
        node_id=report.nodeid,
        browser=browser,
        device=device,
        viewport="Not available",
        user_agent="Not available",
        error_message=report.longreprtext if report.failed else "No error.",
    )

    if page is not None:
        viewport = page.viewport_size
        if viewport is not None:
            detail.viewport = f"{viewport['width']} x {viewport['height']}"
        try:
            detail.user_agent = page.evaluate("() => navigator.userAgent")
        except PlaywrightError as error:
            detail.user_agent = f"Unavailable: {error}"

        if report.failed:
            try:
                screenshot = page.screenshot(full_page=True)
            except PlaywrightError as error:
                detail.screenshot_error = str(error)
            else:
                detail.screenshot_data = b64encode(screenshot).decode("ascii")
                report.extras = getattr(report, "extras", [])
                report.extras.append(
                    extras.png(detail.screenshot_data, name="Screenshot")
                )

    _test_details[report.nodeid] = detail


def pytest_sessionfinish(session: pytest.Session, exitstatus: int) -> None:
    if _details_directory is None:
        return

    _details_directory.mkdir(parents=True, exist_ok=True)
    for node_id, detail in _test_details.items():
        detail_path = _detail_path(node_id)
        if detail_path is not None:
            detail_path.write_text(_render_detail_page(detail), encoding="utf-8")


def pytest_html_results_table_header(cells: list[str]) -> None:
    cells.insert(2, "<th>Scenario</th>")
    cells.insert(3, "<th>Details</th>")


def pytest_html_results_table_row(report: pytest.TestReport, cells: list[str]) -> None:
    scenario = next(
        (value for name, value in report.user_properties if name == "scenario"),
        report.nodeid,
    )
    cells.insert(2, f"<td>{escape(str(scenario))}</td>")

    detail_path = _detail_path(report.nodeid)
    if detail_path is None or report.nodeid not in _test_details:
        cells.insert(3, "<td></td>")
        return

    relative_path = Path(
        os.path.relpath(detail_path, start=_report_path.parent)
    ).as_posix()
    cells.insert(
        3,
        f'<td><a href="{escape(relative_path, quote=True)}">View HTML details</a></td>',
    )
