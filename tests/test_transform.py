from decimal import Decimal
from pyspark.sql import SparkSession
from etl.transform import silver_orders, daily_sales


def test_transforms():
    spark = SparkSession.builder.master("local[1]").appName("phase3-tests").getOrCreate()
    try:
        columns = ["order_id", "customer_id", "product_id", "quantity", "unit_price", "order_date"]
        data = [
            ("1", "C1", "P1", "2", "10.00", "2026-11-01"),
            ("1", "C1", "P1", "2", "10.00", "2026-11-01"),
            ("2", "C2", "P2", "0", "2.00", "2026-11-01"),
        ]
        df = spark.createDataFrame(data, columns)
        good, bad = silver_orders(df)
        assert good.count() == 1
        assert bad.count() == 1
        gold = daily_sales(good).collect()
        assert len(gold) == 1
        assert gold[0]["revenue"] == Decimal("20.00")
    finally:
        spark.stop()
