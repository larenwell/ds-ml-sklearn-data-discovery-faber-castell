# pipelines/scrapping/plazavea.py

# === Imports & Config ===
import requests
import pandas as pd
import time

# === Constants ===
BASE_URL = "https://www.plazavea.com.pe/api/catalog_system/pub/products/search"
SEARCH_TERM = "C:/666/906/1213/"
BATCH_SIZE = 21
DELAY = 1.5  # seconds between requests to avoid overwhelming the server

def fetch_all_products(logger):
    all_products = []
    offset = 0

    while True:
        params = {
            'fq': SEARCH_TERM,
            '_from': offset,
            '_to': offset + BATCH_SIZE - 1
        }

        logger.info(f"Fetching products from {offset} to {offset + BATCH_SIZE - 1}")
        response = requests.get(BASE_URL, params=params)

        if response.status_code not in [200, 206]:
            logger.error(f"Request failed with status code {response.status_code}.")
            break

        products = response.json()
        if not products:
            logger.info("No more products found. Ending pagination.")
            break

        for product in products:
            try:
                item = product["items"][0]
                seller = item["sellers"][0]
                offer = seller["commertialOffer"]

                all_products.append({
                    "name": product.get("productName"),
                    "url": product.get("link"),
                    "brand": product.get("brand"),
                    "old_price": offer.get("ListPrice"),
                    "sale_price": offer.get("Price"),
                    "store": "plazavea",
                })
            except (IndexError, KeyError, TypeError) as e:
                logger.warning(f"Skipping product due to missing data: {e}")
                continue

        offset += BATCH_SIZE
        time.sleep(DELAY)

    logger.info(f"Total products fetched: {len(all_products)}")
    return pd.DataFrame(all_products)