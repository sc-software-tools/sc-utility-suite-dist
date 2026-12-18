"""Writes assets/prices.json: the public price of every Gumroad product and itch.io app, read from the stores.

    python scripts/sync_prices.py

Run by .github/workflows/sync-store-stats.yml. The website never types a price: sc.js fills the price spans from this
file, and build_products.py reads it for nothing but optional extras. Only public prices go in here, nothing private.

Prices are exactly what each store charges, in the store's own currency: no conversion, no estimates.
Keys: GUMROAD_ACCESS_TOKEN and ITCH_API_KEY (environment), or the owner's local key files when run on his PC.
If a store cannot be read, its last published prices are kept. The file is only rewritten when a price changes,
so the workflow commits it only then.
"""
import json
import os
from datetime import datetime, timezone

import requests

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "assets", "prices.json")
GUMROAD_LOCAL = r"C:\Users\Martin\Documents\SC Software Keys\gumroad-token.txt"
ITCH_LOCAL = r"C:\Users\Martin\.sc-secrets\itch-api-key.txt"


def secret(env, path):
    v = os.environ.get(env, "")
    if not v and os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            v = f.read()
    return v.replace(chr(0xFEFF), "").strip()


def money(cents, symbol="$"):
    return f"{symbol}{cents // 100}.{cents % 100:02d}"


def gumroad(token):
    out, page_key = {}, None
    for _ in range(20):
        params = {"access_token": token}
        if page_key:
            params["page_key"] = page_key
        r = requests.get("https://api.gumroad.com/v2/products", params=params, timeout=30)
        if r.status_code != 200:
            raise RuntimeError(f"Gumroad HTTP {r.status_code}")
        body = r.json()
        for p in body.get("products", []):
            if not p.get("published") or p.get("deleted"):
                continue
            entry = {"price": p.get("formatted_price") or money(int(p.get("price") or 0)),
                     "cents": int(p.get("price") or 0), "currency": (p.get("currency") or "usd").lower()}
            # A product is reachable by its custom permalink and by its short link; index both.
            for key in {p.get("custom_permalink") or "", (p.get("short_url") or "").rstrip("/").rsplit("/", 1)[-1]}:
                if key:
                    out[key] = entry
        page_key = body.get("next_page_key")
        if not page_key:
            break
    return out


def itch(key):
    r = requests.get("https://itch.io/api/1/key/my-games", headers={"Authorization": f"Bearer {key}"}, timeout=30)
    if r.status_code != 200:
        raise RuntimeError(f"itch.io HTTP {r.status_code}")
    body = r.json()
    if body.get("errors"):
        raise RuntimeError("itch.io error")
    out = {}
    for g in body.get("games", []):
        if not g.get("published"):
            continue
        slug = (g.get("url") or "").rstrip("/").rsplit("/", 1)[-1]
        cents = int(g.get("min_price") or 0)
        if slug and cents > 0:
            out[slug] = {"price": money(cents), "cents": cents, "currency": "usd"}   # itch.io prices are set in US dollars
    return out


def main():
    old = {}
    if os.path.exists(OUT):
        with open(OUT, encoding="utf-8") as f:
            old = json.load(f)
    new = {"gumroad": old.get("gumroad", {}), "itch": old.get("itch", {})}
    for name, fn, k in (("gumroad", gumroad, secret("GUMROAD_ACCESS_TOKEN", GUMROAD_LOCAL)),
                        ("itch", itch, secret("ITCH_API_KEY", ITCH_LOCAL))):
        if not k:
            print(f"{name}: no key, keeping the last published prices")
            continue
        try:
            got = fn(k)
            if got:
                new[name] = dict(sorted(got.items()))
            print(f"{name}: {len(got)} prices")
        except Exception as e:   # never print the key; the messages above carry none
            print(f"{name}: unavailable ({type(e).__name__}: {str(e)[:120]}), keeping the last published prices")
    if new["gumroad"] == old.get("gumroad") and new["itch"] == old.get("itch"):
        print("prices unchanged")
        return
    new = {"updated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), **new}
    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        json.dump(new, f, indent=1)
        f.write("\n")
    print("prices.json written")


if __name__ == "__main__":
    main()
