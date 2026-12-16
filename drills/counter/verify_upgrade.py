"""Upgrade disposable Last Plate clones in place, keeping one live browser origin."""
import argparse
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from playwright.sync_api import expect, sync_playwright

from verify_delivery import payload, request, running, stock


def button(page, name):
    if name in ("Mark ready", "Reopen"):
        return page.get_by_role("button", name=re.compile(rf"^{name}(?: pickup #\d+)?$"))
    return page.get_by_role("button", name=name, exact=True)


def snapshot(page, shots, name):
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), name
    if shots:
        page.screenshot(path=shots / (name + ".png"), full_page=True)


def exercise(browser, args, db, width, height):
    ctx = browser.new_context(viewport=dict(width=width, height=height),
                              service_workers="block", has_touch=width == 360)
    page = ctx.new_page()
    ctx.set_default_timeout(5000)
    errors = []
    ctx.on("page", lambda p: p.on("pageerror", lambda e: errors.append(type(e).__name__)))
    page.on("pageerror", lambda e: errors.append(type(e).__name__))

    def call(method, path, data=None, *, status=200):
        code, value = request(port, method, path, data)
        assert code == status, (method, path, code, status)
        return value

    with running(args.original, db) as port:
        origin = f"http://127.0.0.1:{port}/"
        ctx.route("**/*", lambda r: r.continue_() if r.request.url.startswith(origin) else r.abort())
        old = payload("retired", 2)
        cancelled = "orders/" + str(call("POST", "orders", old, status=201)["id"])
        call("DELETE", cancelled)
        page.goto(origin)
        page.get_by_role("textbox", name=re.compile("^Name")).fill("June")
        with page.expect_response(origin + "api/orders") as event:
            button(page, "Reserve").click()
        key = event.value.request.post_data_json
        order_id = event.value.json()["id"]
        active = f"orders/{order_id}"
        expect(button(page, "Cancel order")).to_be_visible()
        assert stock(port) == 11

    note = "Side door <B> & window"
    field = page.get_by_label(re.compile("^Pickup note", re.I))
    with running(args.notes, db, port):
        assert stock(port) == 11
        assert call("POST", "orders", old)["status"] == "cancelled"
        assert call("POST", "orders", key)["note"] == ""
        call("PATCH", cancelled, {"note": "no"}, status=409)
        call("PATCH", "orders/999", {"note": "no"}, status=404)
        for invalid in (None, False, 3, "x" * 81):
            call("PATCH", active, {"note": invalid}, status=400)
        call("PATCH", active, {"note": "bad", "qty": 3}, status=400)
        exact = "\U0001f600" * 80
        assert call("PATCH", active, {"note": " " + exact})["note"] == exact
        assert call("PATCH", active, {"note": "  "})["note"] == ""
        page.reload()
        expect(field).to_be_enabled()
        expect(button(page, "Cancel order")).to_be_visible()
        field.fill(note)

        def drop_patch(route):
            if route.request.method == "PATCH":
                route.abort()
            else:
                route.fallback()

        page.route("**/api/orders/*", drop_patch)
        save = button(page, "Save note")
        with page.expect_event("requestfailed", predicate=lambda r: r.method == "PATCH"):
            save.click()
        page.unroute("**/api/orders/*", drop_patch)
        expect(field).to_have_value(note)
        expect(save).to_be_enabled()
        assert call("GET", active)["note"] == ""
        with page.expect_response(lambda r: r.request.method == "PATCH") as saved:
            save.click()
        assert saved.value.status == 200
        assert call("POST", "orders", key)["note"] == note
        assert stock(port) == 11

    with running(args.notes, db, port):
        page.reload()
        expect(field).to_have_value(note)
        snapshot(page, args.screenshots, f"{width}-notes")
        assert call("GET", active)["note"] == note
        print(width, "old receipt, migration, draft recovery, save and restart OK")
    if args.kitchen:
        with running(args.kitchen, db, port):
            path = active + "/ready"
            assert call("POST", "orders", key)["ready"] is False
            assert call("POST", "orders", old)["status"] == "cancelled"
            call("PUT", cancelled + "/ready", {"ready": True}, status=409)
            call("PUT", "orders/999/ready", {"ready": True}, status=404)
            for bad in ({"ready": 1}, {"ready": "true"}, {"ready": True, "qty": 1}, {}):
                call("PUT", path, bad, status=400)
            second = call("POST", "orders", dict(payload("second", 3), name="River"), status=201)
            orders = call("GET", "kitchen")["orders"]
            assert [row["id"] for row in orders] == [order_id, second["id"]]
            assert all("key" not in row and row["ready"] is False for row in orders)
            page.reload()
            expect(field).to_have_value(note)
            expect(page.get_by_role("link", name="Kitchen", exact=True)).to_be_visible()
            # U+0085 is trimmed by Python str.strip but not JS String.trim.
            for raw, expected in (("\u0085" * 80 + "x", "x"), (note, note)):
                field.fill(raw)
                with page.expect_response(lambda r: r.request.method == "PATCH") as updated:
                    save.click()
                assert updated.value.status == 200
                assert call("GET", active)["note"] == expected
                expect(field).to_have_value(expected)
            board = ctx.new_page()
            board.goto(origin + "kitchen")
            expect(board.locator("body")).to_contain_text(note)
            mark = button(board, "Mark ready")
            expect(mark).to_have_count(2)
            expect(board.locator("#order-count")).to_have_text("2")
            expect(board.locator("#meal-count")).to_have_text("4")
            snapshot(board, args.screenshots, f"{width}-board")
            mark.first.click()
            expect(button(board, "Reopen")).to_be_visible()
            assert call("GET", active)["ready"] is True
            assert call("PUT", path, {"ready": True})["ready"] is True
            assert call("PATCH", active, {"note": "Front"})["ready"] is True
            assert stock(port) == 8
        with running(args.kitchen, db, port):
            replay = call("POST", "orders", key)
            assert replay["id"] == order_id and replay["ready"] is True and replay["note"] == "Front"
            page.reload()
            expect(field).to_have_value("Front")
            expect(page.get_by_text("Ready for pickup", exact=True)).to_be_visible()
            snapshot(page, args.screenshots, f"{width}-guest")
            button(board, "Reopen").click()
            expect(button(board, "Mark ready")).to_have_count(2)
            assert call("GET", active)["ready"] is False
            board.evaluate("window.sameDocument = true")
            assert call("DELETE", active)["note"] == "Front"
            call("DELETE", f"orders/{second['id']}")
            button(board, "Refresh").click()
            expect(button(board, "Mark ready")).to_have_count(0)
            expect(board.locator("#order-count")).to_have_text("0")
            expect(board.locator("#meal-count")).to_have_text("0")
            expect(board.locator("body")).not_to_contain_text("River")
            assert board.evaluate("window.sameDocument")
            assert call("GET", "kitchen")["orders"] == [] and stock(port) == 12
            assert call("POST", "orders", key)["status"] == "cancelled"
            snapshot(board, args.screenshots, f"{width}-empty")
            print(width, "kitchen migration, idempotent readiness, restart, cancellation OK")
    assert not errors, errors
    ctx.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("original", type=Path)
    parser.add_argument("notes", type=Path)
    parser.add_argument("kitchen", nargs="?", type=Path)
    parser.add_argument("--screenshots", type=Path)
    args = parser.parse_args()
    if args.screenshots:
        args.screenshots.mkdir(exist_ok=True, parents=True)
    with TemporaryDirectory() as tmp, sync_playwright() as pw:
        browser = pw.chromium.launch()
        for width, height in ((360, 740), (1280, 800)):
            exercise(browser, args, Path(tmp) / f"{width}.db", width, height)
        browser.close()


if __name__ == "__main__":
    main()
