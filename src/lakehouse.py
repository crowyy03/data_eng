import shutil
from pathlib import Path

import pyarrow as pa
from pyiceberg.catalog.sql import SqlCatalog
from pyiceberg.partitioning import PartitionSpec
from pyiceberg.schema import Schema
from pyiceberg.table import Table
from pyspark.sql import DataFrame, SparkSession

# Пути относительные, поэтому каталог и таблицы можно перенести на другой компьютер вместе с папкой lake.
# Запускать всё нужно из корня репозитория.
LAKE = Path("lake")
WAREHOUSE = LAKE / "warehouse"

BRONZE = "bronze.it_vacancies"
SILVER = "silver.devops_vacancies"
GOLD = "gold.skill_stacks"
ANSWERS = "gold.model_answers"

DEVOPS_ROLE = "DevOps-инженер"


def open_catalog() -> SqlCatalog:
    LAKE.mkdir(exist_ok=True)
    catalog = SqlCatalog("hh", uri=f"sqlite:///{LAKE}/catalog.db", warehouse=str(WAREHOUSE))
    for namespace in ("bronze", "silver", "gold"):
        catalog.create_namespace_if_not_exists(namespace)
    return catalog


def recreate_table(catalog: SqlCatalog, name: str, schema: Schema | pa.Schema, spec: PartitionSpec | None = None) -> Table:
    location = WAREHOUSE / name.replace(".", "/")
    if catalog.table_exists(name):
        catalog.drop_table(name)
    shutil.rmtree(location, ignore_errors=True)
    options = {"partition_spec": spec} if spec else {}
    return catalog.create_table(
        name,
        schema=schema,
        location=str(location),
        properties={"write.target-file-size-bytes": str(64 * 1024 * 1024), "write.parquet.compression-codec": "zstd"},
        **options,
    )


def spark_session(app: str, memory: str = "4g") -> SparkSession:
    spark = (
        SparkSession.builder.master("local[*]")
        .appName(app)
        .config("spark.driver.memory", memory)
        .config("spark.driver.maxResultSize", "2g")
        .config("spark.sql.shuffle.partitions", 12)
        .config("spark.ui.port", 4040)
        .config("spark.ui.showConsoleProgress", "false")
        .config("spark.driver.bindAddress", "0.0.0.0")
        .config("spark.sql.session.timeZone", "UTC")
        .getOrCreate()
    )
    spark.sparkContext.setLogLevel("ERROR")
    return spark


def data_files(table: Table, snapshot_id: int | None = None) -> list[str]:
    tasks = list(table.scan(snapshot_id=snapshot_id).plan_files())
    if any(task.delete_files for task in tasks):
        raise ValueError("в снапшоте есть delete-файлы, читать только файлы данных нельзя")
    return [f"file://{Path(task.file.file_path).resolve()}" for task in tasks]


def read_table(spark: SparkSession, table: Table, snapshot_id: int | None = None) -> DataFrame:
    """PyIceberg по метаданным снапшота выдаёт список файлов Parquet, Spark читает именно их."""
    return spark.read.parquet(*data_files(table, snapshot_id))
