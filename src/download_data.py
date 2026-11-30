"""Download the raw datasets used in this project.

Olist Brazilian E-Commerce: real orders from the Olist marketplace (2016-2018),
published by Olist at github.com/olist/work-at-olist-data.

Landing page A/B test: the e-commerce landing page experiment used in Udacity's
A/B testing course (old_page vs new_page, ~294K users, with user country).
"""
from pathlib import Path
import urllib.request

RAW = Path(__file__).resolve().parents[1] / "data" / "raw"
OLIST = "https://raw.githubusercontent.com/olist/work-at-olist-data/master/datasets/"
OLIST_FILES = [
    "olist_customers_dataset", "olist_order_items_dataset", "olist_order_payments_dataset",
    "olist_order_reviews_dataset", "olist_orders_dataset", "olist_products_dataset",
    "olist_sellers_dataset", "product_category_name_translation",
]
AB = "https://raw.githubusercontent.com/FirasBayazed/Udacity-analyse-ab-data/master/"
AB_FILES = ["ab_data", "countries"]


def fetch(url: str, dest: Path) -> None:
    if dest.exists():
        print(f"exists  {dest.name}")
        return
    urllib.request.urlretrieve(url, dest)
    print(f"saved   {dest.name}")


def main() -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    for f in OLIST_FILES:
        fetch(f"{OLIST}{f}.csv", RAW / f"{f}.csv")
    for f in AB_FILES:
        fetch(f"{AB}{f}.csv", RAW / f"{f}.csv")


if __name__ == "__main__":
    main()
