import contextlib
import io
import json
import os
import tempfile
import unittest
from unittest.mock import patch
import scrape

CATEGORY = "https://m.smartstore.naver.com/identity_coffeelab/category/ALL?cp=1"
OLD = {"store": "Identity", "name": "Sidama", "price": 11600,
       "imageUrl": "https://example.com/sidama.png",
       "productUrl": "https://smartstore.naver.com/identity_coffeelab/products/13971568778",
       "soldOut": True, "categoryUrl": CATEGORY}

class IdentityInventoryTests(unittest.TestCase):
    def run_scrape(self, old, result):
        def fixture(url, store_name):
            return result if url == CATEGORY else []
        with tempfile.TemporaryDirectory() as tmp:
            cwd = os.getcwd()
            try:
                os.chdir(tmp)
                with open("products.json", "w", encoding="utf-8") as f:
                    json.dump({"products": [old], "last_scraped": "2026-12-31 09:00"}, f)
                with patch.object(scrape, "scrape_502_coffee", return_value=[]), patch.object(scrape, "scrape_naver_smartstore", side_effect=fixture), patch.object(scrape.time, "sleep"), patch.object(scrape, "SCRAPER_API_KEYS", []), contextlib.redirect_stdout(io.StringIO()):
                    scrape.main()
                with open("products.json", encoding="utf-8") as f:
                    return json.load(f)
            finally:
                os.chdir(cwd)

    def test_fetch_failure_marks_previous_inventory_unconfirmed(self):
        actual = self.run_scrape(OLD, None)
        self.assertEqual(actual["products"], [{**OLD, "stale": True}])
        self.assertEqual(actual["last_scraped"], "2026-12-31 09:00")

    def test_success_clears_stale_for_available_product(self):
        fresh = {**OLD, "soldOut": False}
        actual = self.run_scrape({**OLD, "stale": True}, [fresh])
        self.assertEqual(actual["products"], [fresh])

    def test_success_preserves_genuine_soldout(self):
        actual = self.run_scrape({**OLD, "stale": True}, [OLD])
        self.assertEqual(actual["products"], [OLD])

if __name__ == "__main__":
    unittest.main()
