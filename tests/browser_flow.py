"""Run against a fresh local demo. Creates demo orders and credits."""

import os
from pathlib import Path

from playwright.sync_api import expect, sync_playwright


def test_demo():
    shots = Path(os.getenv("SHOTS", "artifacts"))
    shots.mkdir(exist_ok=True, parents=True)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            executable_path=os.getenv("CHROMIUM"), args=["--no-sandbox"]
        )
        p = browser.new_page(viewport={"width": 1440, "height": 1000})
        errors = []
        p.on("pageerror", lambda err: errors.append(str(err)))
        p.set_default_timeout(60000)
        p.goto("http://localhost:3000", timeout=100000)

        def btn(label):
            return p.get_by_role("button", name=label, exact=True)

        def switch(role):
            p.get_by_label("Demo role").select_option(role)
            expect(p.locator(".profile small")).to_have_text(role, timeout=45000)

        try:
            expect(btn("Approve refund")).to_be_visible(timeout=60000)
            expect(p.locator(".stat").nth(2)).to_contain_text("4", timeout=45000)
            p.wait_for_timeout(800)
            p.screenshot(path=str(shots / "queue.png"), full_page=True)
            btn("Agent trace").click()
            expect(p.get_by_text("Governance gate paused", exact=False)).to_be_visible()
            btn("Audit log").click()
            expect(p.get_by_text("Hash chain verified")).to_be_visible()
            switch("customer")
            btn("Shop").click()
            btn("Buy now · demo").first.click()
            expect(p.locator("article").first).to_contain_text(
                "headphones", timeout=40000
            )
            btn("Request return").first.click()
            p.locator("dialog select").select_option("Damaged")
            p.locator("textarea").fill("The left ear cup is cracked.")
            btn("Submit return").click()
            expect(p.locator("article .badge").first).to_have_text(
                "Needs review", timeout=45000
            )
            switch("reviewer")
            expect(p.locator(".detail")).to_contain_text("left ear cup")
            btn("Approve refund").click()
            p.locator("textarea").fill("Confirmed the original order.")
            p.locator("dialog").get_by_role("button", name="Approve refund").click()
            expect(p.locator("dialog")).to_have_count(0, timeout=30000)
            switch("customer")
            btn("My returns").click()
            expect(p.locator("article .badge").first).to_have_text(
                "Approved", timeout=30000
            )
            switch("admin")
            btn("Refund ledger").click()
            p.locator(".ledger button").first.click()
            btn("Reverse credit").click()
            p.locator("textarea").fill("Correcting the demo credit.")
            p.locator("dialog").get_by_role("button", name="Reverse credit").click()
            expect(p.locator(".detail .badge")).to_have_text("Reversed", timeout=30000)
            p.set_viewport_size({"width": 390, "height": 844})
            p.reload()
            expect(p.locator(".caseRow").first).to_be_visible(timeout=30000)
            p.locator(".caseRow").first.click()
            p.screenshot(path=str(shots / "mobile.png"), full_page=True)
            assert p.evaluate("document.documentElement.scrollWidth<=innerWidth")
            assert not errors, errors
            print(
                "PASS desktop, trace, audit, purchase, submission, review, customer outcome, reversal, mobile"
            )
        except Exception:
            print(p.locator("body").inner_text()[:1100], errors)
            p.screenshot(path=str(shots / "error.png"), full_page=True)
            raise
        finally:
            browser.close()


if __name__ == "__main__":
    test_demo()
