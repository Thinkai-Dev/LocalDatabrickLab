"""Check persisted Delta rows, S3 published objects and business results."""
from decimal import Decimal
from etl import config as c
from etl.pipeline import s3_client
from etl.session import make_spark


def main():
    spark = make_spark()
    try:
        bronze = spark.read.format("delta").load(c.BRONZE)
        silver = spark.read.format("delta").load(c.SILVER)
        gold = spark.read.format("delta").load(c.GOLD)
        assert bronze.count() == 3, "Unexpected Bronze count"
        assert silver.count() == 3, "Unexpected Silver count"
        assert gold.count() == 2, "Expected 2 sales dates"
        sales = {str(x["order_date"]): x for x in gold.collect()}
        assert sales["2026-11-01"]["order_count"] == 2
        assert sales["2026-11-01"]["revenue"] == Decimal("89.48")
        assert sales["2026-11-02"]["order_count"] == 1
        assert sales["2026-11-02"]["revenue"] == Decimal("148.50")
        for bucket, prefix in [(c.PROCESSED_BUCKET, "silver/orders/"),
                               (c.ANALYTICS_BUCKET, "gold/daily_sales/")]:
            objects = s3_client().list_objects_v2(Bucket=bucket, Prefix=prefix).get("Contents", [])
            assert any(o["Key"].endswith(".parquet") for o in objects), f"No Parquet in {bucket}"
        print("PASS: Delta counts, daily revenue, and both S3 Parquet exports")
    finally:
        spark.stop()


if __name__ == "__main__":
    main()
