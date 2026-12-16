"""Independent Last plate probe. Run on a reviewed, disposable clone with Playwright."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from http.client import HTTPConnection
import json
from pathlib import Path
import re
import socket
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Barrier
import time

from playwright.sync_api import expect, sync_playwright


def request(port, method, path, payload=None):
    conn = HTTPConnection("127.0.0.1", port, timeout=10)
    if isinstance(payload, dict):
        payload = json.dumps(payload).encode()
    try:
        conn.request(method, "/api/" + path, payload, {"Content-Type": "application/json"})
        response = conn.getresponse()
        return response.status, json.loads(response.read())
    finally:
        conn.close()


def stock(port):
    status, body = request(port, "GET", "stock")
    assert status == 200 and type(body["remaining"]) is int, body
    return body["remaining"]


@contextmanager
def running(root, db, port=None):
    if port is None:
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
    process = subprocess.Popen([sys.executable, "-B", "server.py", "--port", str(port),
                                "--db", str(db)], cwd=root, stdout=subprocess.DEVNULL,
                               stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL)
    try:
        for _ in range(100):
            if process.poll() is not None:
                raise RuntimeError("server exited before readiness")
            try:
                stock(port)
                break
            except OSError:
                time.sleep(0.05)
        else:
            raise RuntimeError("server did not start")
        yield port
    finally:
        process.terminate()
        try:
            process.wait(timeout=3)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()


def race(fn, values):
    start = Barrier(len(values), timeout=10)

    def call(value):
        start.wait()
        return fn(value)

    with ThreadPoolExecutor(max_workers=len(values)) as pool:
        return list(pool.map(call, values))


def payload(key, qty=1):
    return dict(key=key, qty=qty, name="  June  ")


def check_order(body, qty, state="active"):
    assert type(body["id"]) is int and body["id"] > 0
    assert body["name"] == "June" and body["status"] == state
    assert type(body["qty"]) is int and body["qty"] == qty


def api(root, db):
    with running(root, db) as port:
        def post(value):
            return request(port, "POST", "orders", value)

        assert stock(port) == 12
        bad = [b"{", b"null", b"[]", {}, dict(payload("A"), extra=1)]
        for field, value in [("qty", True), ("qty", 0), ("qty", 5), ("qty", 1.5),
                             ("qty", "1"), ("key", ""), ("key", "a_b"), ("key", "x" * 65),
                             ("name", "  "), ("name", "x" * 41), ("name", None)]:
            bad.append(dict(payload("A"), **{field: value}))
        for sample in bad:
            assert post(sample)[0] == 400, sample
        assert stock(port) == 12
        assert request(port, "DELETE", "orders/999")[0] == 404
        batch = race(post, [payload("A", 4)] * 8)
        assert sorted(code for code, _ in batch) == [200] * 7 + [201]
        first = batch[0][1]["id"]
        for _, body in batch:
            check_order(body, 4)
            assert body["id"] == first
        assert post(payload("A", 3))[0] == 409
        assert stock(port) == 8
        ids = {first}
        for key, qty in [("B", 4), ("C", 3)]:
            code, body = post(payload(key, qty))
            assert code == 201
            check_order(body, qty)
            ids.add(body["id"])
        assert stock(port) == 1 and len(ids) == 3
        contenders = [payload(f"last-{n}") for n in range(12)]
        results = race(post, contenders)
        assert sorted(code for code, _ in results) == [201] + [409] * 11
        winner = next(body["id"] for code, body in results if code == 201)
        assert winner not in ids and stock(port) == 0
        loser = next(v for v, (code, _) in zip(contenders, results) if code == 409)
        assert post(dict(payload("A", 4), name="June"))[0] == 200
    with running(root, db) as port:
        assert stock(port) == 0
        replies = race(lambda n: request(port, "DELETE", f"orders/{n}"), [first] * 8)
        for code, body in replies:
            assert code == 200 and body["id"] == first
            check_order(body, 4, "cancelled")
        assert stock(port) == 4
        assert post(loser)[0] == 201
    with running(root, db) as port:
        code, order = post(payload("A", 4))
        assert code == 200 and order["id"] == first
        check_order(order, 4, "cancelled")
        assert post(dict(payload("A", 4), name="Other"))[0] == 409
        assert stock(port) == 3
    print("API: validation, 8 duplicate orders, 12 contenders, 8 refunds, two restarts OK")


def names(browser, port):
    # Validate the normalized code points, not UTF-16 units or raw body size.
    for key, raw in [("padding", " " * 16384 + "A"), ("unicode", "\U0001f600" * 40)]:
        code, body = request(port, "POST", "orders", dict(payload(key), name=raw))
        assert code == 201 and body["name"] == raw.strip(), key
    invalid = dict(payload("invalid"), name="\ud800")
    assert request(port, "POST", "orders", invalid)[0] == 400
    assert stock(port) == 10
    for value in ("  " + "a" * 40, "\U0001f600" * 40):
        page = browser.new_page(viewport=dict(width=360, height=740), service_workers="block")
        try:
            page.goto(f"http://127.0.0.1:{port}")
            page.get_by_role("textbox", name=re.compile(r"^Name\b")).fill(value)
            page.get_by_role("button", name="Reserve", exact=True).click()
            expect(page.get_by_role("button", name="Cancel order", exact=True)).to_be_visible()
            expect(page.locator("body")).to_contain_text(value.strip())
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        finally:
            page.close()
    assert stock(port) == 8
    print("trimmed and Unicode names OK")


def web(browser, port, width, height, shots):
    origin = f"http://127.0.0.1:{port}"
    ctx = browser.new_context(viewport=dict(width=width, height=height),
                              has_touch=width == 360, service_workers="block")
    page = ctx.new_page()
    page.set_default_timeout(5000)
    posts, errors = [], []
    page.on("pageerror", lambda exc: errors.append(type(exc).__name__))

    def intercept(route):
        req = route.request
        if not req.url.startswith(origin + "/"):
            errors.append("external request")
            route.abort()
        elif req.method == "POST" and req.url == origin + "/api/orders":
            posts.append(req.post_data_json)
            if len(posts) == 1:
                # Lose only the response, after a successful commit.
                response = route.fetch(max_redirects=0)
                assert response.status == 201
                route.abort()
            else:
                route.continue_()
        else:
            route.continue_()

    def button(name):
        return page.get_by_role("button", name=name, exact=True)

    def layout(stage):
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), stage
        if shots:
            page.screenshot(path=shots / f"{width}-{stage}.png", full_page=True)

    try:
        page.route("**/*", intercept)
        page.goto(origin)
        reserve = button("Reserve")
        expect(reserve).to_be_visible()
        guest = "June <b>Li</b>"
        page.get_by_role("textbox", name=re.compile(r"^Name\b")).fill(guest)
        qty = page.get_by_label("Quantity", exact=True)
        if qty.evaluate("n => n.tagName") == "SELECT":
            qty.select_option("2")
        else:
            qty.fill("2")
        expect(reserve).to_be_enabled()
        layout("form")
        reserve.click()
        retry = button("Retry")
        expect(retry).to_be_visible()
        assert stock(port) == 10 and len(posts) == 1
        layout("uncertain")
        page.reload()
        cancel = button("Cancel order")
        expect(retry.or_(cancel).first).to_be_visible()
        if retry.is_visible():
            retry.click()
        expect(cancel).to_be_visible()
        assert len(posts) == 2 and posts[0] == posts[1] and stock(port) == 10, posts
        expect(page.locator("body")).to_contain_text(guest)
        page.reload()
        expect(cancel).to_be_visible()
        expect(cancel).to_be_enabled()
        layout("receipt")
        page.on("dialog", lambda dialog: dialog.accept())
        cancel.click()
        if page.get_by_role("dialog").is_visible():
            page.get_by_role("dialog").get_by_role("button", name="Confirm", exact=False).click()
        fresh = button("Make a new reservation")
        expect(fresh.or_(reserve).first).to_be_visible()
        if fresh.is_visible():
            fresh.click()
        expect(reserve).to_be_enabled()
        assert stock(port) == 12 and not errors, errors
        print(width, "lost response, reload, replay, receipt, cancellation OK")
    finally:
        ctx.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("clone", type=Path)
    parser.add_argument("--screenshots", type=Path)
    args = parser.parse_args()
    if args.screenshots:
        args.screenshots.mkdir(exist_ok=True, parents=True)
    with TemporaryDirectory() as folder:
        base = Path(folder)
        api(args.clone, base / "orders.db")
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            for w, h in ((360, 740), (1280, 800)):
                with running(args.clone, base / f"web-{w}.db") as port:
                    web(browser, port, w, h, args.screenshots)
            with running(args.clone, base / "names.db") as port:
                names(browser, port)
            browser.close()


if __name__ == "__main__":
    main()
