"""Record the browser shots of the demo video with Playwright.

    python demo/browser.py OWNER/NAME OUTPUT_DIR [SHOT ...]

Each shot opens public pages of the demo repository, logged out, scrolls
slowly and outlines what the subtitle talks about. It writes OUTPUT_DIR/
bNN-name.webm at 1280 x 720. Needs `pip install playwright` and
`playwright install chromium`; behind a proxy, set HTTPS_PROXY.
"""

from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

from playwright.sync_api import Page, TimeoutError, sync_playwright

SIZE = {"width": 1280, "height": 720}
OUTLINE = "3px solid #f78166"


def pause(page: Page, seconds: float) -> None:
    page.wait_for_timeout(int(seconds * 1000))


def scroll_to(page: Page, locator, offset: int = 160) -> None:
    """Scroll smoothly until the element sits near the top, below the header."""
    top = locator.evaluate(
        f"e => e.getBoundingClientRect().top + window.scrollY - {offset}"
    )
    page.evaluate(f"window.scrollTo({{top: {max(top, 0)}, behavior: 'smooth'}})")
    pause(page, 1.5)


def outline(locator) -> None:
    locator.evaluate(
        f"e => {{ e.style.outline = '{OUTLINE}'; e.style.outlineOffset = '4px';"
        " e.style.borderRadius = '6px'; }"
    )


def show(page: Page, locator, seconds: float = 3, offset: int = 160) -> None:
    try:
        locator.wait_for(state="attached", timeout=8000)
    except TimeoutError:
        print(f"  not found, skipped: {locator}", file=sys.stderr)
        return
    scroll_to(page, locator, offset)
    outline(locator)
    pause(page, seconds)


def open_page(page: Page, url: str) -> None:
    page.goto(url, wait_until="load")
    try:
        # GitHub sometimes keeps a connection open: do not wait for it forever.
        page.wait_for_load_state("networkidle", timeout=10000)
    except TimeoutError:
        pass
    # The cookie banner and the sign-up prompts are noise in the video.
    page.add_style_tag(
        content="#ghcc, .js-cookie-consent-banner, cookie-consent-link,"
        " .signup-prompt-bg { display: none !important; }"
    )
    pause(page, 2)


def shot_pr1(page: Page, base: str) -> None:
    """Scene 1: the pull request that adds the agent layer, merged."""
    open_page(page, f"{base}/pull/1")
    show(page, page.get_by_text("Merged", exact=True).first, 2, offset=200)
    show(page, page.get_by_text("checks passed").last, 3)
    show(page, page.get_by_text("merged commit").last, 2)


def shot_pr2(page: Page, base: str) -> None:
    """Scene 3: the commit signed as an agent's, and the red check."""
    open_page(page, f"{base}/pull/2")
    pause(page, 1)
    # The timeline folds the commit message: the commit page shows it whole.
    open_page(page, f"{base}/pull/2/commits")
    page.get_by_role("link", name="docs: explain the test command").first.click()
    page.wait_for_load_state("networkidle")
    pause(page, 1.5)
    show(page, page.get_by_text("Co-Authored-By: Claude").first, 4, offset=300)
    open_page(page, f"{base}/pull/2/checks")
    workflow = page.get_by_text("No agent signature", exact=True).first
    outline(workflow)
    pause(page, 1.5)
    workflow.click()
    page.wait_for_load_state("networkidle")
    pause(page, 1.5)
    # The run summary is public; the log with the hook's message needs a login.
    show(page, page.get_by_text("Failure", exact=True).first, 4, offset=300)


def shot_issue3(page: Page, base: str) -> None:
    """Scene 4: the issue filled with the bug form."""
    open_page(page, f"{base}/issues/3")
    pause(page, 1)
    show(page, page.get_by_role("heading", name="What happened?").first, 2.5)
    show(page, page.get_by_role("heading", name="What did you expect?").first, 3)


def shot_pr5(page: Page, base: str) -> None:
    """Scene 6: the pull request of the agent, checked, reviewed and merged."""
    open_page(page, f"{base}/pull/5")
    show(page, page.get_by_role("heading", name="Description").first, 4)
    show(page, page.get_by_role("heading", name="How has this been tested?").first, 3)
    show(page, page.get_by_text("The fallback to world matches the issue.").first, 3)
    show(page, page.get_by_text("checks passed").last, 3)
    show(page, page.get_by_text("merged commit").last, 3)


SHOTS = {
    "b01-pr1": shot_pr1,
    "b03-pr2": shot_pr2,
    "b04-issue3": shot_issue3,
    "b06-pr5": shot_pr5,
}


def main() -> int:
    repo, out = sys.argv[1], Path(sys.argv[2])
    wanted = sys.argv[3:] or list(SHOTS)
    out.mkdir(parents=True, exist_ok=True)
    proxy = os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy")
    with sync_playwright() as p:
        browser = p.chromium.launch(proxy={"server": proxy} if proxy else None)
        for name in wanted:
            context = browser.new_context(
                viewport=SIZE,
                record_video_dir=str(out / "raw"),
                record_video_size=SIZE,
                color_scheme="dark",
                locale="en-US",
                ignore_https_errors=bool(proxy),
            )
            page = context.new_page()
            SHOTS[name](page, f"https://github.com/{repo}")
            video = page.video.path()
            context.close()
            shutil.move(video, out / f"{name}.webm")
            print(f"recorded {out / name}.webm")
        browser.close()
    shutil.rmtree(out / "raw", ignore_errors=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
