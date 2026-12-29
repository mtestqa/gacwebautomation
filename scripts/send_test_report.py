"""Email pytest HTML reports through the Resend API, without SMTP."""

from __future__ import annotations

import argparse
import base64
import html
import json
import os
from pathlib import Path
import urllib.error
from urllib.request import Request, urlopen
import xml.etree.ElementTree as ET


RESEND_API_URL = "https://api.resend.com/emails"
MAX_ATTACHMENT_BYTES = 39 * 1024 * 1024


def _read_test_counts(junit_path: Path) -> dict[str, int]:
    if not junit_path.is_file():
        raise FileNotFoundError(f"JUnit results file not found: {junit_path}")

    root = ET.parse(junit_path).getroot()
    suites = [root] if root.tag == "testsuite" else root.findall("testsuite")
    if not suites:
        raise ValueError(f"No test suites found in JUnit results: {junit_path}")

    counts = {
        key: sum(int(suite.get(key, "0")) for suite in suites)
        for key in ("tests", "failures", "errors", "skipped")
    }
    counts["passed"] = max(
        0,
        counts["tests"]
        - counts["failures"]
        - counts["errors"]
        - counts["skipped"],
    )
    return counts


def _read_attachments(report_path: Path, details_directory: Path) -> list[dict[str, str]]:
    if not report_path.is_file():
        raise FileNotFoundError(f"HTML report not found: {report_path}")
    if not details_directory.is_dir():
        raise FileNotFoundError(f"HTML detail pages not found: {details_directory}")

    detail_paths = sorted(details_directory.glob("*.html"))
    report_content = report_path.read_text(encoding="utf-8")
    for detail_path in detail_paths:
        report_content = report_content.replace(
            f"{details_directory.name}/{detail_path.name}",
            f"detail-{detail_path.name}",
        )

    attachments = [
        {
            "filename": report_path.name,
            "content": base64.b64encode(report_content.encode("utf-8")).decode(
                "ascii"
            ),
        }
    ]
    for detail_path in detail_paths:
        detail_content = detail_path.read_text(encoding="utf-8").replace(
            f"../{report_path.name}", report_path.name
        )
        attachments.append(
            {
                "filename": f"detail-{detail_path.name}",
                "content": base64.b64encode(detail_content.encode("utf-8")).decode(
                    "ascii"
                ),
            }
        )

    encoded_size = sum(len(item["content"]) for item in attachments)
    if encoded_size > MAX_ATTACHMENT_BYTES:
        raise ValueError(
            "Report attachments exceed Resend's 40 MB limit after Base64 encoding."
        )
    return attachments


def _build_payload(
    report_path: Path,
    details_directory: Path,
    junit_path: Path,
    sender: str,
    recipients: list[str],
) -> dict[str, object]:
    counts = _read_test_counts(junit_path)
    attachments = _read_attachments(report_path, details_directory)
    status = (
        "FAILED"
        if counts["failures"] or counts["errors"] or counts["tests"] == 0
        else "PASSED"
    )

    run_url = ""
    repository = os.environ.get("GITHUB_REPOSITORY")
    run_id = os.environ.get("GITHUB_RUN_ID")
    if repository and run_id:
        server_url = os.environ.get("GITHUB_SERVER_URL", "https://github.com")
        run_url = f"{server_url}/{repository}/actions/runs/{run_id}"

    run_link = (
        f'<p><a href="{html.escape(run_url, quote=True)}">'
        "Open this GitHub Actions run</a></p>"
        if run_url
        else ""
    )
    summary = (
        f"<p><strong>{status}</strong> — {counts['tests']} tests: "
        f"{counts['passed']} passed, {counts['failures']} failed, "
        f"{counts['errors']} errors, {counts['skipped']} skipped.</p>"
        f"<p>Attached: {len(attachments)} HTML file(s), including the report "
        "and per-test detail pages. Save them together to keep report links "
        "working.</p>"
        f"{run_link}"
    )
    text_summary = (
        f"{status} — {counts['tests']} tests: {counts['passed']} passed, "
        f"{counts['failures']} failed, {counts['errors']} errors, "
        f"{counts['skipped']} skipped. "
        f"{len(attachments)} HTML report/detail file(s) are attached."
    )
    if run_url:
        text_summary += f"\nGitHub Actions run: {run_url}"

    return {
        "from": sender,
        "to": recipients,
        "subject": f"[{status}] GAC Playwright results",
        "html": f"<!doctype html><html><body>{summary}</body></html>",
        "text": text_summary,
        "attachments": attachments,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", type=Path, default=Path("report.html"))
    parser.add_argument(
        "--details-directory", type=Path, default=Path("report-details")
    )
    parser.add_argument(
        "--junit", type=Path, default=Path("test-results/junit.xml")
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate and summarize the email without sending it.",
    )
    args = parser.parse_args()

    sender = os.environ.get("RESEND_FROM", "").strip()
    if not sender:
        raise ValueError("Set RESEND_FROM to the verified sender email address.")

    recipients = [
        address.strip()
        for address in os.environ.get("TEST_REPORT_RECIPIENTS", "").split(",")
        if address.strip()
    ]
    if not recipients:
        raise ValueError("Set TEST_REPORT_RECIPIENTS to one or more email addresses.")

    payload = _build_payload(
        args.report,
        args.details_directory,
        args.junit,
        sender,
        recipients,
    )
    if args.dry_run:
        print(
            f"Dry run validated {len(payload['attachments'])} HTML attachment(s) "
            f"for {', '.join(recipients)}; no email was sent."
        )
        return

    api_key = os.environ.get("RESEND_API_KEY", "").strip()
    if not api_key:
        raise ValueError("Set RESEND_API_KEY in the GitHub Actions secret.")

    request = Request(
        RESEND_API_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with urlopen(request, timeout=30) as response:
            response_body = response.read().decode("utf-8")
    except urllib.error.HTTPError as error:
        response_body = error.read().decode("utf-8", errors="replace")
        raise RuntimeError(
            f"Resend API returned HTTP {error.code}: {response_body}"
        ) from error

    response_data = json.loads(response_body)
    email_id = response_data.get("id")
    if not email_id:
        raise RuntimeError(f"Resend response did not contain an email id: {response_body}")
    print(f"Resend accepted the report email (id: {email_id}).")


if __name__ == "__main__":
    main()
