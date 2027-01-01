import contextlib
import io
import json
import os
import tempfile
import unittest
from unittest.mock import patch

import scrape

CATEGORY = "https://502coffee.com/category/%EC%9B%90%EB%91%90/24/"
HTML = """
<ul class="prdList">
  <li id="anchorBoxId_1">
    <div class="thumbnail"><a href="/product/test/1/"><img src="//example.com/bean.png" /></a></div>
    <div class="description" ec-data-price="25500">
      <div class="name"><a><span>상품명 :</span><span>Test Blend</span></a></div>
      <ul class="spec"><li>판매가 25,500원</li></ul>
      <img alt="품절" />
    </div>
  </li>
</ul>
"""

class Coffee502Tests(unittest.TestCase):
    def test_public_product_parsed(self):
        with patch.object(scrape, "fetch_502_browser_html", return_value=HTML):
            products = scrape.scrape_502_coffee()
        self.assertEqual(len(products), 1)
        self.assertEqual(products[0]["store"], "502")
        self.assertEqual(products[0]["name"], "Test Blend")
        self.assertEqual(products[0]["price"], 25500)
        self.assertEqual(products[0]["imageUrl"], "https://example.com/bean.png")
        self.assertEqual(products[0]["productUrl"], "https://502coffee.com/product/test/1/")
        self.assertTrue(products[0]["soldOut"])
        self.assertEqual(products[0]["categoryUrl"], CATEGORY)

    def test_unavailable_or_empty_page_is_failure(self):
        for result in (None, "<html><title>Verification</title></html>", HTML.replace("ec-data-price=\"25500\"", "ec-data-price=\"0\"").replace("25,500원", "unknown")):
            with self.subTest(result=result), patch.object(scrape, "fetch_502_browser_html", return_value=result):
                self.assertIsNone(scrape.scrape_502_coffee())


    def test_redirected_challenge_stops_without_interaction(self):
        with patch("playwright.sync_api.sync_playwright") as factory:
            browser = factory.return_value.__enter__.return_value.chromium.launch.return_value
            page = browser.new_page.return_value
            page.url = "https://veritas-hub.cafe24.com/challenge"
            page.goto.return_value.status = 200
            self.assertIsNone(scrape.fetch_502_browser_html())
            page.goto.assert_called_once()
            page.locator.assert_not_called()
            page.content.assert_not_called()
            browser.close.assert_called_once()
    def test_main_preserves_previous_502_on_failure(self):
        old = {"store": "502", "name": "Old Blend", "price": 10000, "imageUrl": "https://example.com/old.png", "productUrl": "https://502coffee.com/product/old/2/", "soldOut": False, "categoryUrl": CATEGORY}
        with tempfile.TemporaryDirectory() as tmp:
            original_cwd = os.getcwd()
            try:
                os.chdir(tmp)
                with open("products.json", "w", encoding="utf-8") as f:
                    json.dump({"products": [old], "last_scraped": "2026-12-02 12:00", "count": 1}, f)
                with patch.object(scrape, "scrape_502_coffee", return_value=None), patch.object(scrape, "scrape_naver_smartstore", return_value=[]), patch.object(scrape.time, "sleep"), patch.object(scrape, "SCRAPER_API_KEYS", []), contextlib.redirect_stdout(io.StringIO()):
                    scrape.main()
                with open("products.json", encoding="utf-8") as f:
                    actual = json.load(f)
                self.assertEqual(actual["products"], [{**old, "stale": True}])
                self.assertEqual(actual["last_scraped"], "2026-12-02 12:00")
            finally:
                os.chdir(original_cwd)

if __name__ == "__main__":
    unittest.main()
