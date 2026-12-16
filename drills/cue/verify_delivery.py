"""Black-box checks for a clean Cue desk clone. Requires Playwright Chromium."""
import argparse
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread

from playwright.sync_api import expect, sync_playwright


@contextmanager
def serve(source):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path not in ("/", "/index.html"):
                self.send_error(404)
                return
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(source)

        def log_message(self, *args):
            pass

    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        worker = Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}/"
        finally:
            server.shutdown()
            worker.join()


def check(page, url, width, height, output):
    errors = []
    page.on("pageerror", lambda error: errors.append(type(error).__name__))
    page.set_default_timeout(2500)
    page.set_viewport_size(dict(width=width, height=height))

    def restrict(route):
        if route.request.url == url and route.request.is_navigation_request():
            route.continue_()
        else:
            errors.append("unexpected request")
            route.abort()

    page.route("**/*", restrict)
    page.goto(url)

    def button(name):
        return page.get_by_role("button", name=name, exact=True)

    field = page.get_by_role("textbox", name="Cue sheet", exact=True)
    heading = page.get_by_role("heading", level=1)
    back, advance = button("Back"), button("Next")
    first, second = "Lights <b>blue</b> & sound", "Opening remarks"
    last = "Z" * 260
    field.fill(f" \n  {first}   \n \n{second}\n{second}\n{last}\n")
    button("Load").click()
    expect(heading).to_have_text(first)
    expect(back).to_be_disabled()
    expect(advance).to_be_enabled()
    if output:
        page.screenshot(path=output / f"live-{width}.png")
    for node in (heading, advance, back):
        expect(node).to_be_in_viewport(ratio=0.99)
    for node in (advance, back):
        box = node.bounding_box()
        assert min(box["width"], box["height"]) >= 44, "small navigation target"
    print(width, "initial and layout OK", flush=True)
    advance.click()
    expect(heading).to_have_text(second)
    page.reload()
    expect(heading).to_have_text(second)
    advance.focus()
    page.keyboard.press("ArrowRight")
    expect(heading).to_have_text(second)
    page.keyboard.press("ArrowRight")
    expect(heading).to_have_text(last)
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), "overflow"
    page.keyboard.press("ArrowLeft")
    expect(heading).to_have_text(second)
    advance.click()
    expect(heading).to_have_text(last)
    advance.click()
    complete = page.get_by_text("Show complete", exact=True)
    expect(complete.first).to_be_visible()
    expect(advance).to_be_disabled()
    page.reload()
    expect(complete.first).to_be_visible()
    back.click()
    expect(heading).to_have_text(last)
    print(width, "keyboard, duplicate, long cue and completion OK", flush=True)

    page.evaluate("""() => {
        const set = Storage.prototype.setItem;
        window.restoreWrites = () => { Storage.prototype.setItem = set; };
        Storage.prototype.setItem = () => { throw new DOMException('Full', 'QuotaExceededError'); };
    }""")
    back.click()
    expect(heading).to_have_text(second)
    warning = page.get_by_text("Not saved", exact=False).first
    expect(warning).to_be_visible()
    back.click()
    back.click()
    expect(heading).to_have_text(first)
    expect(warning).to_be_visible()
    page.evaluate("window.restoreWrites()")
    button("Retry").click()
    expect(warning).not_to_be_visible()
    page.reload()
    expect(heading).to_have_text(first)
    expect(back).to_be_disabled()
    assert not errors, errors
    print(width, "write failure and latest-state recovery OK", flush=True)


def check_touch_transition(browser, url, output):
    context = browser.new_context(viewport={"width": 360, "height": 740},
                                  has_touch=True, service_workers="block")
    try:
        page = context.new_page()
        page.route("**/*", lambda route: route.continue_()
                   if route.request.url == url else route.abort())
        page.goto(url)
        page.get_by_role("textbox", name="Cue sheet", exact=True).fill("A" * 1200 + "\nShort live")
        page.get_by_role("button", name="Load", exact=True).tap()
        # A real tap scrolls distant navigation into view, unlike a DOM click.
        advance = page.get_by_role("button", name="Next", exact=True)
        advance.tap()
        heading = page.get_by_role("heading", level=1)
        expect(heading).to_have_text("Short live")
        if output:
            page.screenshot(path=output / "after-long.png")
        for node in (heading, advance, page.get_by_role("button", name="Back", exact=True)):
            expect(node).to_be_in_viewport(ratio=0.99)
        print("360 touch transition OK", flush=True)
    finally:
        context.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("clone", type=Path)
    parser.add_argument("--screenshots", type=Path)
    args = parser.parse_args()
    if args.screenshots:
        args.screenshots.mkdir(parents=True, exist_ok=True)
    failed = []
    with serve((args.clone / "index.html").read_bytes()) as url, sync_playwright() as pw:
        browser = pw.chromium.launch()
        for width, height in ((360, 740), (1280, 800)):
            context = browser.new_context(service_workers="block", has_touch=width < 500)
            page = context.new_page()
            try:
                check(page, url, width, height, args.screenshots)
            except Exception as exc:
                failed.append(width)
                print(width, type(exc).__name__, str(exc)[:300])
                if args.screenshots:
                    page.screenshot(path=args.screenshots / f"failure-{width}.png")
            finally:
                context.close()
        check_touch_transition(browser, url, args.screenshots)
        browser.close()
    if failed:
        raise SystemExit(f"Failed widths: {failed}")


if __name__ == "__main__":
    main()
