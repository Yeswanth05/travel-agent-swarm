"""Browser tests for the web UI, using Playwright and a fake session (nothing is billed).

    .venv\\Scripts\\python -m pip install playwright
    .venv\\Scripts\\python -m playwright install chromium
    .venv\\Scripts\\python tests\\test_ui.py
"""

import json
import sys
import tempfile
import threading
import time
from http.server import ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import app  # noqa: E402
from playwright.sync_api import expect, sync_playwright  # noqa: E402

PLAN = {
    "destination": "Testville, Nowhere", "currency": "GBP",
    "costs": {"transport": 600, "stay": 700, "food": 400, "activities": 200, "other": 100},
    "total_estimated_cost": 2000,
    "days": [{"date": "2027-04-05", "plan": "Arrive <b>bold</b> and settle in."},
             {"date": "2027-04-06", "plan": "Museum day."}],
    "sections": {"destination": "About Testville.", "transport": "By train.", "stay": "A flat.",
                 "food": "Tapas.", "activities": "Walks."},
    "age_group_notes": {"adults": "Carry ID."},
    "sources": ["https://example.com/a"],
    "open_issues": ["Prices are estimates."],
}


class FakeSession:
    """Stands in for TripSession: same interface, no API calls."""
    count = 0
    messages = []
    ask_permission = False

    def __init__(self, client, title, approve, emit):
        FakeSession.count += 1
        self.id, self.emit, self.approve = f"sesn_fake{FakeSession.count}", emit, approve
        self.folder = app.OUTPUT_DIR / self.id

    def run_turn(self, text):
        FakeSession.messages.append(text)
        if len(FakeSession.messages) == 1:
            if FakeSession.ask_permission:
                class Call:
                    name, input = "bash", {"command": "ls"}
                self.allowed = self.approve(Call)
            for name in ("Destination Specialist", "Transport Specialist"):
                self.emit("started", name)
            time.sleep(1.2)
            for name in ("Destination Specialist", "Transport Specialist"):
                self.emit("reply", name)
        self.emit("message", "All done <script>alert(1)</script>")
        return "end_turn"

    def download(self):
        self.folder.mkdir(parents=True, exist_ok=True)
        (self.folder / "plan.json").write_text(json.dumps(PLAN), encoding="utf-8")
        (self.folder / "itinerary.docx").write_bytes(b"fake docx")
        return [self.folder / "plan.json", self.folder / "itinerary.docx"]

    def cost(self):
        return 0.42


def start_server(tmp):
    app.TripSession = FakeSession
    app.make_client = lambda: None
    app.OUTPUT_DIR = Path(tmp)
    server = ThreadingHTTPServer(("127.0.0.1", 0), app.Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, f"http://127.0.0.1:{server.server_port}"


def new_page(browser, url):
    app.JOB.reset()
    FakeSession.messages = []
    page = browser.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(url)
    expect(page.locator("[name=origin]")).to_have_value("London")
    return page, errors


def test_defaults_and_presets(page):
    f = lambda name: page.locator(f"[name={name}]")
    expect(f("destination")).to_have_value("Barcelona")
    expect(f("budget")).to_have_value("2500")
    expect(f("t_children")).to_have_value("2")
    expect(f("diet")).to_have_value("one child has a peanut allergy")
    page.select_option("#preset", "seniors")
    expect(f("origin")).to_have_value("Delhi")
    expect(f("currency")).to_have_value("INR")
    expect(f("t_seniors")).to_have_value("2")
    page.select_option("#preset", "__blank")
    expect(f("origin")).to_have_value("")
    expect(f("t_adults")).to_have_value("1")
    page.click("#defaults")
    expect(f("origin")).to_have_value("London")
    expect(page.locator("#preset")).to_have_value("")


def test_validation_errors(page):
    page.fill("[name=destination]", "")
    page.click("#go")  # the browser's required-field check stops this before the server
    assert page.evaluate("!document.getElementById('form').checkValidity()")
    assert not FakeSession.messages
    page.click("#defaults")
    page.fill("[name=end_date]", "2027-04-01")
    page.click("#go")
    expect(page.locator("#err")).to_contain_text("end date is before")
    page.click("#defaults")
    page.fill("[name=currency]", "POUNDS")
    page.fill("[name=currency]", "GB1")
    page.click("#go")
    expect(page.locator("#err")).to_contain_text("three-letter code")
    page.click("#defaults")
    for g in ("infants", "children", "teens", "adults", "seniors"):
        page.fill(f"[name=t_{g}]", "0")
    page.click("#go")
    expect(page.locator("#err")).to_contain_text("at least one traveller")
    page.click("#defaults")
    page.fill("[name=budget]", "-5")  # the browser's own min=1 check stops this before the server
    page.click("#go")
    assert page.evaluate("!document.getElementById('form').checkValidity()")
    assert not FakeSession.messages, "an invalid form must not start a session"


def test_full_run(page):
    page.click("#go")
    expect(page.locator("#go")).to_have_text("Planning…")
    expect(page.locator("#go")).to_be_disabled()
    agent = page.locator('.agent[data-a="Destination Specialist"]')
    expect(agent).to_have_class("agent working")
    expect(page.locator("#log")).to_contain_text("Destination Specialist started")
    # finished: itinerary, costs, downloads, change box
    expect(page.locator("#dest")).to_have_text("Itinerary · Testville, Nowhere", timeout=10000)
    expect(agent).to_have_class("agent done")
    expect(page.locator("#go")).to_be_enabled()
    expect(page.locator(".day")).to_have_count(2)
    expect(page.locator(".day").first).to_contain_text("Day 1 · 2027-04-05")
    assert page.locator(".day b >> nth=0").inner_text().startswith("Day 1")
    assert page.locator(".day").first.locator("b").count() == 1, "model text must be escaped, not HTML"
    expect(page.locator("#costs")).to_contain_text("Total GBP 2,000 of GBP 2,500 budget")
    expect(page.locator("#costs")).to_contain_text("GBP 500 to spare")
    expect(page.locator("#costs .bar")).to_have_count(5)
    expect(page.locator("#issues li")).to_have_text(["Prices are estimates."])
    expect(page.locator("#spent")).to_contain_text("$0.42 of $3.00")
    expect(page.locator("#log")).to_contain_text("All done <script>")  # shown as text
    assert page.locator("#log script").count() == 0
    # detail tabs
    expect(page.locator("#detail")).to_have_text("About Testville.")
    page.click('#tabs button[data-k="food"]')
    expect(page.locator("#detail")).to_have_text("Tapas.")
    page.click('#tabs button[data-k="sources"]')
    expect(page.locator("#detail")).to_have_text("https://example.com/a")
    # download
    with page.expect_download() as info:
        page.click('a.dl:has-text("itinerary.docx")')
    assert Path(info.value.path()).read_bytes() == b"fake docx"
    # follow-up change
    expect(page.locator("#changebox")).to_be_visible()
    page.fill("#changetext", "make it cheaper")
    page.click("#send")
    expect(page.locator("#log")).to_contain_text("You: make it cheaper")
    expect(page.locator("#send")).to_be_enabled(timeout=10000)
    assert FakeSession.messages[-1] == "make it cheaper"
    assert FakeSession.count >= 1


def test_over_budget_and_brief(page):
    page.fill("[name=budget]", "1500")
    page.click("#go")
    expect(page.locator("#costs .total")).to_contain_text("over by GBP 500", timeout=10000)
    expect(page.locator("#costs .total")).to_have_class("total over")
    brief = FakeSession.messages[0]
    assert "Budget: 1500 GBP" in brief and "From: London" in brief and "2 children" in brief, brief


def test_approval_banner(page):
    FakeSession.ask_permission = True
    try:
        page.click("#go")
        expect(page.locator("#approve")).to_be_visible(timeout=5000)
        expect(page.locator("#tool")).to_have_text("bash")
        page.click("#no")
        expect(page.locator("#approve")).to_be_hidden(timeout=5000)
        expect(page.locator("#dest")).to_be_visible(timeout=10000)
    finally:
        FakeSession.ask_permission = False


def test_second_plan_while_running_is_refused(page):
    page.click("#go")
    status = page.evaluate("""async () => (await fetch('/api/plan', {method:'POST',
        body: JSON.stringify(read())})).status""")
    assert status == 409, status
    expect(page.locator("#dest")).to_be_visible(timeout=10000)


TESTS = [test_defaults_and_presets, test_validation_errors, test_full_run,
         test_over_budget_and_brief, test_approval_banner, test_second_plan_while_running_is_refused]


def main():
    failed = 0
    with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
        server, url = start_server(tmp)
        browser = pw.chromium.launch()
        for test in TESTS:
            page, errors = new_page(browser, url)
            try:
                test(page)
                assert not errors, f"JavaScript errors: {errors}"
                print(f"PASS  {test.__name__}")
            except Exception as error:  # report and carry on with the next test
                failed += 1
                shot = Path(tmp) / f"{test.__name__}.png"
                page.screenshot(path=str(shot), full_page=True)
                print(f"FAIL  {test.__name__}: {str(error)[:600]}\n      screenshot: {shot}")
                shot.replace(ROOT / "tests" / shot.name)
            page.close()
        browser.close()
        server.shutdown()
    print(f"\n{len(TESTS) - failed}/{len(TESTS)} passed")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
