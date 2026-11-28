"""Run all stages: S3 source -> local Delta Bronze/Silver/Gold -> S3 Parquet exports."""
import argparse
from pathlib import Path
import shutil
import tempfile
import boto3
from botocore.config import Config
from delta.tables import DeltaTable
from pyspark.sql import functions as F
from pyspark.sql.types import StructType, StructField, StringType

from etl import config as c
from etl.session import make_spark
from etl.transform import silver_orders, daily_sales

SCHEMA = StructType([StructField(k, StringType(), True) for k in
    ("order_id", "customer_id", "product_id", "quantity", "unit_price", "order_date")])


def s3_client():
    return boto3.client("s3", endpoint_url=c.ENDPOINT, region_name="us-east-1",
        aws_access_key_id="test", aws_secret_access_key="test",
        config=Config(s3={"addressing_style": "path"}))


def import_source(s3, tempdir):
    dst = Path(tempdir) / "orders.csv"
    s3.download_file(c.RAW_BUCKET, "orders/orders.csv", str(dst))
    return str(dst)


def merge_bronze(spark, incoming):
    source = incoming.dropDuplicates()  # repeated identical file rows are not double-counted
    # Only unique nonempty IDs can be used as business keys in Delta MERGE.
    source = source.filter(F.col("order_id").isNotNull() & (F.length(F.trim("order_id")) > 0))
    # Make one deterministic source row per order ID before MERGE.
    from pyspark.sql import Window
    w = Window.partitionBy("order_id").orderBy(
        F.col("order_date").desc_nulls_last(), F.col("quantity").desc_nulls_last(),
        F.col("unit_price").desc_nulls_last(), F.col("customer_id").desc_nulls_last(),
        F.col("product_id").desc_nulls_last())
    source = (source.withColumn("_rank", F.row_number().over(w))
                    .filter("_rank=1").drop("_rank"))
    if not DeltaTable.isDeltaTable(spark, c.BRONZE):
        source.write.format("delta").mode("overwrite").save(c.BRONZE)
    else:
        (DeltaTable.forPath(spark, c.BRONZE).alias("t")
         .merge(source.alias("s"), "t.order_id = s.order_id")
         .whenMatchedUpdateAll().whenNotMatchedInsertAll().execute())


def overwrite_delta(df, path):
    df.write.format("delta").mode("overwrite").option("overwriteSchema", "true").save(path)


def export_parquet(df, bucket, prefix, s3, tempdir):
    export_dir = Path(tempdir) / f"export-{bucket}"
    df.coalesce(1).write.mode("overwrite").parquet(str(export_dir))
    # Export stable data files without changing Delta transaction logs.
    paginator = s3.get_paginator("list_objects_v2")
    keys = [obj["Key"] for page in paginator.paginate(Bucket=bucket, Prefix=prefix)
            for obj in page.get("Contents", [])]
    for n in range(0, len(keys), 1000):
        s3.delete_objects(Bucket=bucket, Delete={"Objects": [{"Key": k} for k in keys[n:n+1000]]})
    for index, part in enumerate(sorted(export_dir.glob("part-*.parquet"))):
        s3.upload_file(str(part), bucket, f"{prefix}part-{index:05d}.parquet")


def run():
    Path(c.ROOT).mkdir(parents=True, exist_ok=True)
    spark = make_spark()
    try:
        with tempfile.TemporaryDirectory(prefix="retail-etl-") as tempdir:
            s3 = s3_client()
            raw_file = import_source(s3, tempdir)
            raw = spark.read.option("header", "true").schema(SCHEMA).csv(raw_file)
            merge_bronze(spark, raw)
            bronze = spark.read.format("delta").load(c.BRONZE)
            silver, rejected = silver_orders(bronze)
            # materialize deterministic outputs before writing files
            overwrite_delta(silver, c.SILVER)
            overwrite_delta(rejected, c.QUARANTINE)
            silver_persisted = spark.read.format("delta").load(c.SILVER)
            gold = daily_sales(silver_persisted)
            overwrite_delta(gold, c.GOLD)
            gold_persisted = spark.read.format("delta").load(c.GOLD)
            export_parquet(silver_persisted, c.PROCESSED_BUCKET, "silver/orders/", s3, tempdir)
            export_parquet(gold_persisted, c.ANALYTICS_BUCKET, "gold/daily_sales/", s3, tempdir)
            n_bronze = bronze.count()
            n_silver = silver_persisted.count()
            n_rejected = spark.read.format("delta").load(c.QUARANTINE).count()
            n_gold = gold_persisted.count()
            assert n_bronze == n_silver + n_rejected, "Unexpected dropped/duplicate records"
            print(f"SUCCESS bronze={n_bronze} silver={n_silver} rejected={n_rejected} gold_days={n_gold}")
            gold_persisted.show(truncate=False)
    finally:
        spark.stop()


if __name__ == "__main__":
    run()
