from pyspark.sql import SparkSession
from delta import configure_spark_with_delta_pip


def make_spark():
    builder = (
        SparkSession.builder
        .master("local[2]")
        .appName("retail-local-databricks-etl")
        .config("spark.driver.memory", "3g")
        .config("spark.sql.shuffle.partitions", "2")
        .config("spark.ui.enabled", "false")
        .config("spark.sql.extensions", "io.delta.sql.DeltaSparkSessionExtension")
        .config("spark.sql.catalog.spark_catalog", "org.apache.spark.sql.delta.catalog.DeltaCatalog")
        .config("spark.databricks.delta.retentionDurationCheck.enabled", "false")
    )
    # The Delta jar is resolved from Maven and cached in spark-ivy.
    spark = configure_spark_with_delta_pip(builder).getOrCreate()
    spark.sparkContext.setLogLevel("WARN")
    return spark
