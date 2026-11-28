from pyspark.sql import functions as F
from pyspark.sql import Window
from pyspark.sql.types import DecimalType


def typed_orders(df):
    """Normalize incoming strings. Invalid numeric/date values become null."""
    return (df.select(
        F.trim("order_id").alias("order_id"),
        F.trim("customer_id").alias("customer_id"),
        F.trim("product_id").alias("product_id"),
        F.col("quantity").cast("int").alias("quantity"),
        F.col("unit_price").cast(DecimalType(12, 2)).alias("unit_price"),
        F.to_date("order_date", "yyyy-MM-dd").alias("order_date"),
    ))


def deduplicate(df):
    # Deterministic preference when an order_id appears more than once.
    w = Window.partitionBy("order_id").orderBy(
        F.col("order_date").desc_nulls_last(),
        F.col("quantity").desc_nulls_last(),
        F.col("unit_price").desc_nulls_last(),
        F.col("customer_id").desc_nulls_last(),
        F.col("product_id").desc_nulls_last(),
    )
    return (df.withColumn("_rank", F.row_number().over(w))
              .filter(F.col("_rank") == 1).drop("_rank"))


def split_quality(df):
    invalid = (
        F.col("order_id").isNull() | (F.length("order_id") == 0) |
        F.col("customer_id").isNull() | (F.length("customer_id") == 0) |
        F.col("product_id").isNull() | (F.length("product_id") == 0) |
        F.col("quantity").isNull() | (F.col("quantity") <= 0) |
        F.col("unit_price").isNull() | (F.col("unit_price") < 0) |
        F.col("order_date").isNull()
    )
    return df.filter(~invalid), df.filter(invalid)


def silver_orders(df):
    clean, rejected = split_quality(typed_orders(df))
    good = deduplicate(clean).withColumn(
        "total_amount", (F.col("quantity") * F.col("unit_price")).cast(DecimalType(18, 2))
    )
    return good, rejected


def daily_sales(df):
    return (df.groupBy("order_date")
              .agg(F.count("order_id").alias("order_count"),
                   F.sum("total_amount").cast(DecimalType(20, 2)).alias("revenue"))
              .orderBy("order_date"))
