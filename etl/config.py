import os
from pathlib import Path

RAW_BUCKET = os.getenv("RAW_BUCKET", "retail-lab-raw")
PROCESSED_BUCKET = os.getenv("PROCESSED_BUCKET", "retail-lab-processed")
ANALYTICS_BUCKET = os.getenv("ANALYTICS_BUCKET", "retail-lab-analytics")
ENDPOINT = os.getenv("AWS_ENDPOINT_URL", "http://localstack:4566")
ROOT = Path(os.getenv("LAKEHOUSE_ROOT", "/workspace/lakehouse"))
BRONZE = str(ROOT / "bronze" / "orders")
SILVER = str(ROOT / "silver" / "orders")
QUARANTINE = str(ROOT / "silver" / "rejected_orders")
GOLD = str(ROOT / "gold" / "daily_sales")
