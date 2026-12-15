"""Read-only F04 rehearsal of the toy UI. Requires Linux Docker and Playwright."""
import argparse
import json
import subprocess
from contextlib import contextmanager
from pathlib import Path
from uuid import uuid4

from playwright.sync_api import expect, sync_playwright


def docker(*args):
    return subprocess.check_output(["docker", *args], text=True, timeout=90).strip()


@contextmanager
def service(image, network):
    cid = docker("run", "--rm", "-d", "--network", network, image)
    try:
        # No published port: probe over loopback inside the cold container.
        docker("exec", cid, "python", "-c", """
import json, time, urllib.request
url = 'http://127.0.0.1:8080'
for attempt in range(50):
    try:
        with urllib.request.urlopen(url + '/health', timeout=1) as r:
            assert r.status == 200 and json.load(r)['status'] == 'ok'
        break
    except OSError:
        time.sleep(.1)
else:
    raise RuntimeError('no health response')
with urllib.request.urlopen(url + '/counter', timeout=2) as r:
    assert json.load(r)['value'] == 0
with urllib.request.urlopen(url + '/counter/increment', data=b'', timeout=2) as r:
    assert json.load(r)['value'] == 1
""")
        yield cid
    finally:
        docker("rm", "-f", cid)


def inspect_page(browser, url, out, width, height):
    context = browser.new_context(viewport=dict(width=width, height=height))
    page = context.new_page()
    page.set_default_timeout(5000)
    errors = []
    page.on("pageerror", lambda error: errors.append(error.name))
    try:
        page.goto(url, wait_until="networkidle")
        value = page.get_by_test_id("counter-value")
        button = page.get_by_test_id("increment-button")
        initial = int(value.inner_text())
        viewport = page.evaluate("""() => ({
            overflow: document.documentElement.scrollWidth > innerWidth,
            aboveFold: [...document.querySelectorAll('h1, [data-testid]')].every(el => {
                const r = el.getBoundingClientRect();
                return r.width && r.height && r.left >= 0 && r.right <= innerWidth &&
                       r.top >= 0 && r.bottom <= innerHeight;
            })
        })""")
        page.keyboard.press("Tab")
        expect(button).to_be_focused()
        focus = button.evaluate("el => el.matches(':focus-visible') && getComputedStyle(el).outlineStyle !== 'none'")
        page.screenshot(path=out / f"{width}-focus.png")
        page.keyboard.press("Enter")
        expect(value).to_have_text(str(initial + 1))
        before = page.locator("body").inner_text()
        context.set_offline(True)
        with page.expect_event("requestfailed", predicate=lambda r: r.method == "POST"):
            page.keyboard.press("Enter")
        page.wait_for_timeout(1500)
        expect(value).to_have_text(str(initial + 1))
        changed = before != page.locator("body").inner_text()
        page.screenshot(path=out / f"{width}-offline.png")
        context.set_offline(False)
        page.keyboard.press("Enter")
        expect(value).to_have_text(str(initial + 2))
        page.reload(wait_until="networkidle")
        expect(value).to_have_text(str(initial + 2))
        return dict(width=width, **viewport, focus=focus, keyboard=True,
                    offline_text_changed=changed, page_errors=len(errors), retry=True)
    finally:
        context.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    if args.out.resolve().is_relative_to(args.stage.resolve()):
        parser.error("keep screenshots outside the build context")
    args.out.mkdir(mode=0o700, parents=True)
    name = "toy-f04-" + uuid4().hex
    docker("build", "--network=none", "-q", "-t", name, str(args.stage))
    try:
        with service(name, "none"):
            print("network=none cold start and HTTP: PASS", flush=True)
        # Host Chromium reaches a fresh container on an internal bridge.
        network = docker("network", "create", "--internal", name)
        try:
            with service(name, network) as cid, sync_playwright() as pw:
                ip = docker("inspect", "-f", "{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}", cid)
                browser = pw.chromium.launch()
                try:
                    results = [inspect_page(browser, f"http://{ip}:8080/", args.out, w, h)
                               for w, h in [(375, 812), (1280, 720)]]
                finally:
                    browser.close()
        finally:
            docker("network", "rm", network)
    finally:
        docker("image", "rm", name)
    summary = json.dumps(results, indent=2)
    (args.out / "observations.json").write_text(summary + "\n", encoding="utf-8")
    print(summary)
    if any(r["overflow"] or not r["aboveFold"] or not r["focus"] or
           not r["offline_text_changed"] or r["page_errors"] for r in results):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
