"""Phase 0: confirm PySpark 4.1.4 + iceberg-spark-runtime-4.1_2.13:1.11.0 can write and read an Iceberg table.

Run: spark-submit --conf spark.jars.ivy=/tmp/.ivy --packages org.apache.iceberg:iceberg-spark-runtime-4.1_2.13:1.11.0 this_file
(inside apache/spark:4.1.4-python3; the .config(spark.jars.packages) line alone is too late to load the jar).
"""  # what this file does

from pyspark.sql import SparkSession  # the entry point to Spark

spark = (  # build a local Spark session with an Iceberg catalog
    SparkSession.builder.appName("canary-iceberg-check")  # name shown in the Spark UI
    .config("spark.jars.packages", "org.apache.iceberg:iceberg-spark-runtime-4.1_2.13:1.11.0")  # Iceberg for Spark 4.1
    .config("spark.sql.extensions", "org.apache.iceberg.spark.extensions.IcebergSparkSessionExtensions")  # Iceberg SQL
    .config("spark.sql.catalog.local", "org.apache.iceberg.spark.SparkCatalog")  # a catalog named "local"
    .config("spark.sql.catalog.local.type", "hadoop")  # simplest catalog: metadata kept as files
    .config("spark.sql.catalog.local.warehouse", "/tmp/warehouse")  # inside the container only
    .config("spark.driver.memory", "1g")  # stay inside the 3 GB Docker cap
    .getOrCreate()  # start Spark
)
spark.sql("CREATE TABLE IF NOT EXISTS local.probe.t (day DATE, value DOUBLE) USING iceberg")  # empty Iceberg table
spark.sql("INSERT INTO local.probe.t VALUES (DATE'2024-01-01', 1.0), (DATE'2024-01-02', 2.0), (DATE'2024-01-03', 3.0)")  # 3 rows
rows, total = spark.sql("SELECT count(*), sum(value) FROM local.probe.t").first()  # read them back
snapshots = spark.sql("SELECT count(*) FROM local.probe.t.snapshots").first()[0]  # Iceberg keeps one snapshot per write
print(f"SPARK_ICEBERG_RESULT spark={spark.version} rows={rows} sum={total} snapshots={snapshots}")  # one line to grep
spark.stop()  # shut Spark down
