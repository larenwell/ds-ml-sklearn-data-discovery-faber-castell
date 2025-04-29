# pipelines/scrapping/tailoy.py

# === Imports & Config ===
import requests
import pandas as pd
import time

# === Scraping Function ===
def fetch_all_products(logger):
    logger.info("🔎 Scraping Tailoy started")

    try:
        # API Setup
        url = "https://recommender.scarabresearch.com/merchants/173AA6EFD188AF11/"
        params = {
            "pv": "1996192245",
            "xp": "1",
            "f": "f:SEARCH,l:200,o:0",
            "cv": "1",
            "ca": "",
            "q": "boligrafos",
            "cp": "1",
            "vi": "29DBE7A797B2193A"
        }

        response = requests.get(url, params=params)
        response.raise_for_status()

        data = response.json()

        # Transform the data
        colnames = data["schema"]
        products = pd.DataFrame(data["products"]).T
        products.columns = colnames

        products = products[["link", "title", "msrp", "price", "brand", "description", "available"]]
        products.columns = ["url", "name", "old_price", "sale_price", "brand", "description", "available"]
        products["store"] = "tailoy"

        logger.info(f"✅ Scraped {products.shape[0]} products from Tailoy")
        return products

    except Exception as e:
        logger.error(f"❌ Error scraping Tailoy: {e}")
        return pd.DataFrame()