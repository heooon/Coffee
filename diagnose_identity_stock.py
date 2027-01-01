import json
import os
import re
import sys
import requests
from bs4 import BeautifulSoup

URL = "https://m.smartstore.naver.com/identity_coffeelab/category/ALL?cp=1"
TARGET = "13971568778"
key = os.environ.get("SCRAPER_API_KEY")
if not key:
    sys.exit("Existing collector service is not configured")
params = {"api_key": key, "url": URL}
if os.environ.get("SCRAPER_API_PREMIUM", "").lower() == "true":
    params["premium"] = "true"
try:
    response = requests.get("https://api.scraperapi.com", params=params, timeout=50, allow_redirects=False)
except requests.RequestException:
    sys.exit("Collector service request failed (not retried)")
if response.status_code != 200:
    sys.exit(f"Collector service HTTP {response.status_code} (not retried)")
soup = BeautifulSoup(response.text, "html.parser")
tag = soup.find("script", string=re.compile(r"window\.__PRELOADED_STATE__\s*="))
if not tag:
    sys.exit("Normal product data absent; stopped without retry")
match = re.search(r"window\.__PRELOADED_STATE__\s*=\s*({.+?});?\s*$", tag.string.strip(), re.DOTALL)
if not match:
    sys.exit("Product data could not be parsed")
try:
    data = json.loads(match.group(1).replace(":undefined", ":null").replace(": undefined", ": null"))
except ValueError:
    sys.exit("Product data is not valid JSON")

def walk(value, path=""):
    if isinstance(value, dict):
        if str(value.get("id") or value.get("productNo") or "") == TARGET:
            yield path, value
        for k, v in value.items():
            yield from walk(v, f"{path}/{k}")
    elif isinstance(value, list):
        for i, v in enumerate(value):
            yield from walk(v, f"{path}/{i}")

found = list(walk(data))
if not found:
    sys.exit("Expected product not present")
for path, p in found:
    safe = {}
    for k, v in p.items():
        if any(t in k.lower() for t in ("status", "stock", "sold", "sale", "option", "purchase", "display", "available")) and isinstance(v, (bool, int, float, type(None))):
            safe[k] = v
        elif k in ("productStatusType", "saleStatusType", "displayStatusType", "stockQuantity", "stockManagementType", "optionType") and isinstance(v, str) and re.fullmatch(r"[A-Za-z0-9_ -]{1,40}", v):
            safe[k] = v
    safe["current_rule_soldOut"] = p.get("productStatusType") == "OUTOFSTOCK" or p.get("stockQuantity") == 0
    msg = json.dumps(safe, ensure_ascii=True, sort_keys=True)
    print(f"::notice title=Inventory diagnostic::{msg.replace('%', '%25')}")
    print("Matching product fields:", msg)
print(f"Matched {len(found)} product records.")
