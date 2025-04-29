# pipelines/scrapper.py

import os
import re
import unicodedata
import pandas as pd
from datetime import datetime
from pipelines.utils.logger import setup_logger
from pipelines.scrapping.wong import fetch_all_products as wong_scrape
from pipelines.scrapping.metro import fetch_all_products as metro_scrape
from pipelines.scrapping.plazavea import fetch_all_products as plazavea_scrape
from pipelines.scrapping.tailoy import fetch_all_products as tailoy_scrape

# === Set up ===
logger = setup_logger("scrapper")
OUTPUT_DIR = "data/raw/scrapper"
os.makedirs(OUTPUT_DIR, exist_ok=True)
DATE = datetime.today().strftime('%Y%m%d')

# === Utils ===
def remove_tildes(text):
    if pd.isna(text):
        return text
    return ''.join(
        c for c in unicodedata.normalize('NFD', text)
        if unicodedata.category(c) != 'Mn'
    )

# === Main ===
def main():
    logger.info("🚀 Starting full scraping pipeline")

    logger.info("🛒 Scraping Metro")
    metro_df = metro_scrape(logger)

    logger.info("🛍️ Scraping Wong")
    wong_df = wong_scrape(logger)

    logger.info("📚 Scraping Plaza Vea")
    plazavea_df = plazavea_scrape(logger)

    logger.info("📦 Scraping Tailoy")
    tailoy_df = tailoy_scrape(logger)    
    tailoy_df.drop(columns=["available", "description"], inplace=True)

    logger.info("🤖 Processing the data")
    data = pd.concat([metro_df, wong_df, plazavea_df, tailoy_df], ignore_index=True)
    logger.info(f"🗂️  Combined shape: {data.shape[0]:,.0f} rows, {data.shape[1]} columns")

    # Normalize text
    data["name"] = data["name"].str.lower().apply(remove_tildes)
    data["brand"] = data["brand"].str.lower().apply(remove_tildes)

    # Deduplicate
    data = data.drop_duplicates(subset=["name", "brand"])
    logger.info(f"🧹 After deduplication: {data.shape[0]:,.0f} rows")

    # Price handling
    data["listprice"] = data[["old_price", "sale_price"]].max(axis=1)
    data["saleprice"] = data["sale_price"]
    data["discount"] = data["listprice"] - data["saleprice"]
    data = data[data["listprice"] > 0]
    data["discount_pct"] = data["discount"] / data["listprice"]
    data.drop(columns=["old_price", "sale_price"], inplace=True)
    logger.info(f"💰 After pricing logic: {data.shape[0]:,.0f} rows")

    # Filter by product keyword
    data = data[data["name"].str.contains("boli")]
    data.loc[:,"date"] = DATE
    logger.info(f"🔍 After filtering 'boli': {data.shape[0]:,.0f} rows")

    # Save
    output_path = f"{OUTPUT_DIR}/{DATE}_bolis.csv"
    data.to_csv(output_path, index=False, encoding="cp1252")
    logger.info(f"✅ Scraping complete. Data saved to {output_path}")

if __name__ == "__main__":
    main()


