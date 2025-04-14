# pipelines/scrapping/plaza_vea.py

# === Imports & Config ===
import os
import re
import time
import random
import numpy as np
import pandas as pd
from tqdm import tqdm
from openai import OpenAI
from datetime import datetime
from selenium import webdriver
from selenium.webdriver.common.by import By
from pipelines.utils.logger import setup_logger
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import NoSuchElementException
from webdriver_manager.chrome import ChromeDriverManager


BASE_URL = "https://www.plazavea.com.pe/libreria-y-oficina/utiles-escolares-y-de-oficina/lapices-y-lapiceros"
DATE = datetime.today().strftime('%Y%m%d')
OUTPUT_DIR = "data/raw"
STORE_NAME = "Plaza Vea"

# === Driver Setup ===
def get_stealth_driver(headless=True):
    options = Options()
    if headless:
        options.add_argument("--headless=new")
        options.add_argument("--disable-gpu")
    options.add_argument("--disable-blink-features=AutomationControlled")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--disable-infobars")
    options.add_argument("--start-maximized")
    options.add_argument("--window-size=1920,1080")
    options.add_argument("--lang=es-PE,es;q=0.9")
    options.add_argument("--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36")
    
    service = Service(ChromeDriverManager().install())
    driver = webdriver.Chrome(service=service, options=options)

    driver.execute_cdp_cmd("Page.addScriptToEvaluateOnNewDocument", {
        "source": """
        Object.defineProperty(navigator, 'webdriver', { get: () => undefined });
        window.navigator.chrome = { runtime: {} };
        Object.defineProperty(navigator, 'languages', { get: () => ['es-PE', 'es'] });
        Object.defineProperty(navigator, 'plugins', { get: () => [1, 2, 3] });
        """
    })
    return driver

# === Utilities ===
def safe_get_text(div, class_name):
    try:
        return div.find_element(By.CLASS_NAME, class_name).get_attribute("textContent").strip()
    except NoSuchElementException:
        return None

def safe_get_attr(div, class_name, attr):
    try:
        if class_name == "Showcase__content":
            return div.get_attribute(attr)
        else:
            return div.find_element(By.CLASS_NAME, class_name).get_attribute(attr)
    except NoSuchElementException:
        return None

def clean_price(text):
    if pd.isna(text):
        return None
    return float(re.sub(r"[^\d.]", "", text))

# === Extraction Logic ===
def extract_units(text):
    if pd.isna(text):
        return None

    # Step 1: '6un', '12 un'
    if (match := re.search(r"(\d+)\s*un\b", text, flags=re.IGNORECASE)):
        return int(match.group(1))

    # Step 2: Promo pattern like '3x2'
    if (promo_match := re.search(r"\b(\d+)\s*[xX]\s*(\d+)\b", text)):
        return max(int(promo_match.group(1)), int(promo_match.group(2)))

    # Step 3: x2 or x 2, standalone
    if (single_match := re.search(r"\b[xX]\s*(\d+)\b", text)):
        return int(single_match.group(1))

    # Step 4: '6 pack', '5pack', 'paquete 3', etc.
    if (pack_match := re.search(r"(?:pack|paquete|caja|estuche)[\s\-:]*?(\d+)|(\d+)[\s\-:]*?(?:pack|paquete|caja|estuche)", text, flags=re.IGNORECASE)):
        return int(next(filter(None, pack_match.groups())))

    return None 

# === Scraping ===
def accept_cookies(driver):
    try:
        cookie_button = WebDriverWait(driver, 5).until(
            EC.element_to_be_clickable((By.CLASS_NAME, "CookieConsentBanner__button"))
        )
        cookie_button.click()
        print("🍪 Cookie banner accepted.")
    except:
        print("✅ No cookie banner to click.")

def get_total_pages(driver):
    max_pag = driver.find_element(By.CLASS_NAME, "pagination__nav").find_elements(By.TAG_NAME, "span")[-2].text
    return int(max_pag)

def extract_items_from_page(driver, page_number=None):
    if page_number:
        driver.get(f"{BASE_URL}?page={page_number}")
        time.sleep(random.uniform(2, 4))
    divs = driver.find_elements(By.CLASS_NAME, "Showcase__content")
    items = []
    for div in tqdm(divs, desc=f"Scraping items page {page_number or 1}", unit="item"):
        item = {
            "name": safe_get_attr(div, "Showcase__content", "title"),
            "url": safe_get_attr(div, "Showcase__link", "href"),
            "brand": safe_get_text(div, "Showcase__brand"),
            "old_price": safe_get_text(div, "Showcase__oldPrice"),
            "sale_price": safe_get_text(div, "Showcase__salePrice"),
            "store": STORE_NAME,
        }
        items.append(item)
    return items

# === Main Pipeline ===
def run_scraper():
    logger.info("Starting Plaza Vea scraping process...")
    driver = get_stealth_driver(headless=True)
    driver.get(BASE_URL)
    accept_cookies(driver)

    logger.info("Scraping first page...")
    all_items = extract_items_from_page(driver)

    total_pages = get_total_pages(driver)
    logger.info(f"Detected {total_pages} total pages.")

    for page in range(2, total_pages + 1):
        logger.info(f"Scraping page {page}...")
        items = extract_items_from_page(driver, page_number=page)
        all_items.extend(items)

    driver.quit()
    logger.info("Scraping complete. Driver closed.")
    return pd.DataFrame(all_items)

def post_process(data):
    logger.info("Processing raw data...")
    data = data[data["name"].str.lower().str.contains("boligrafo|bolígrafo", na=False)].reset_index(drop=True)
    data["store"] = STORE_NAME
    data["date"] = DATE
    data["old_price"] = data["old_price"].apply(clean_price)
    data["sale_price"] = data["sale_price"].apply(clean_price)
    data["units"] = data["name"].apply(extract_units)
    logger.info("Data processing complete.")
    return data

def save_data(data):
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    file_name = f"{DATE}_plaza_vea_bolis.csv"
    path = os.path.join(OUTPUT_DIR, file_name)
    data.to_csv(path, index=False, encoding="cp1252")
    logger.info(f"Data saved to {path}")