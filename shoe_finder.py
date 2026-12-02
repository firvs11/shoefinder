import json
import os
import re
import time

import requests

from telegram_notify import send_telegram

WEBSITES = {
    "PEAK": "https://www.peaksports.tn",
    "ANTA": "https://antasport.tn",
}

TARGET_SIZES = {"38", "40", "42", "43"}
MAX_PRICE = 120.0

PAGE_SIZE = 250   # Shopify maximum per page
MAX_PAGES = 20    # safety limit

HEADERS = {"User-Agent": "Mozilla/5.0"}

# File where the script remembers which alerts were already sent
STATE_FILE = "sent_alerts.json"


def load_sent():
    if os.path.exists(STATE_FILE):
        try:
            with open(STATE_FILE, "r", encoding="utf-8") as f:
                return set(json.load(f))
        except Exception:
            pass
    return set()


def save_sent(sent):
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(sorted(sent), f, indent=2)

# Words that suggest a real shoe
SHOE_KEYWORDS = [
    "running", "runner", "run",
    "sneaker", "sneakers",
    "basketball", "basket ball",
    "training shoe", "training shoes",
    "walking shoe", "walking shoes",
    "sport shoe", "sport shoes",
    "sport footwear",
    "chaussure", "chaussures",
    "footwear",
    "tennis shoe", "tennis shoes",
    "football shoe", "football shoes",
    "street shoe", "street shoes",
    "trail shoe", "trail shoes",
]

# Products we NEVER want
EXCLUDED_KEYWORDS = [
    "slipper", "slippers",
    "claquette", "claquettes",
    "tong", "tongs",
    "flip flop", "flip-flop",
    "sandal", "sandals",
    "sandale", "sandales",
    "mule", "mules",
    "sock", "socks",
    "chausette", "chaussette", "chausettes", "chaussettes",
    "ballon", "ball",
    "accessoire", "accessoires",
    "hat", "cap", "caps",
    "t-shirt", "shirt",
    "short", "shorts",
    "pants", "trousers",
    "jacket", "veste",
    "sweatshirt", "hoodie",
    "bag", "backpack",
]


def build_pattern(words):
    """Match whole words only, so 'cap' does not match inside other words."""
    escaped = "|".join(re.escape(w) for w in words)
    return re.compile(rf"\b(?:{escaped})s?\b", re.IGNORECASE)


SHOE_RE = build_pattern(SHOE_KEYWORDS)
EXCLUDED_RE = build_pattern(EXCLUDED_KEYWORDS)


def normalize_size(value):
    if value is None:
        return ""
    value = str(value).strip().lower()
    value = value.replace("eu", "").replace("size", "").strip()
    if value.endswith(".0"):
        value = value[:-2]
    return value


def is_real_shoe(product):
    searchable = " ".join([
        product.get("title", ""),
        product.get("product_type", ""),
        " ".join(product.get("tags", [])),
    ])
    if EXCLUDED_RE.search(searchable):
        return False
    return bool(SHOE_RE.search(searchable))


def get_matching_variants(product):
    matches = []
    for variant in product.get("variants", []):
        if not variant.get("available", False):
            continue
        try:
            price = float(str(variant.get("price", "0")))
        except ValueError:
            continue
        if price > MAX_PRICE:
            continue
        options = [variant.get("option1"), variant.get("option2"), variant.get("option3")]
        for option in options:
            size = normalize_size(option)
            if size in TARGET_SIZES:
                matches.append({"size": size, "price": price})
                break
    return matches


def fetch_all_products(session, base_url):
    """Download every page of the catalogue, not just the first 250 products."""
    products = []
    for page in range(1, MAX_PAGES + 1):
        response = session.get(
            f"{base_url}/products.json",
            params={"limit": PAGE_SIZE, "page": page},
            timeout=30,
        )
        response.raise_for_status()
        batch = response.json().get("products", [])
        if not batch:
            break
        products.extend(batch)
        if len(batch) < PAGE_SIZE:
            break
        time.sleep(1)  # be polite to the server
    return products


def main():
    session = requests.Session()
    session.headers.update(HEADERS)

    found_count = 0
    new_count = 0
    sent = load_sent()

    with open("matches.txt", "w", encoding="utf-8") as output:
        for store, website in WEBSITES.items():
            print("\nScanning:", store)
            current_keys = set()
            try:
                products = fetch_all_products(session, website)
                print("Products received:", len(products))

                for product in products:
                    if not is_real_shoe(product):
                        continue

                    matches = get_matching_variants(product)
                    if not matches:
                        continue

                    product_url = f"{website}/products/{product.get('handle', '')}"
                    sizes = ", ".join(sorted({m["size"] for m in matches}))
                    price = min(m["price"] for m in matches)

                    message = (
                        f"STORE: {store}\n"
                        f"SHOE: {product.get('title', 'Unknown')}\n"
                        f"SIZES: {sizes}\n"
                        f"PRICE: {price:.3f} TND\n"
                        f"LINK: {product_url}\n"
                        f"{'-' * 40}\n"
                    )
                    print(message)
                    output.write(message)
                    found_count += 1

                    # Send a Telegram alert only if this one is new
                    key = f"{store}|{product.get('handle', '')}|{sizes}|{price:.3f}"
                    current_keys.add(key)
                    if key not in sent:
                        alert = (
                            f"{product.get('title', 'Unknown')}\n"
                            f"Store: {store}\n"
                            f"Sizes: {sizes}\n"
                            f"Price: {price:.3f} TND\n"
                            f"{product_url}"
                        )
                        if send_telegram(alert):
                            new_count += 1
                        else:
                            current_keys.discard(key)  # try again next run

                # Forget items that are gone, so a restock alerts you again
                sent = {k for k in sent if not k.startswith(store + "|")} | current_keys

            except Exception as error:
                print("Error with", store, ":", error)

    save_sent(sent)

    print("\nFinished.")
    print("Matching products found:", found_count)
    print("New Telegram alerts sent:", new_count)
    print("Results saved in matches.txt")


if __name__ == "__main__":
    main()
