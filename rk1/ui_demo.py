"""Считает пары навыков, как в rk1.ipynb, и держит Spark UI на http://localhost:4040 до Ctrl+C.

Запуск из корня репозитория: docker compose exec lab python rk1/ui_demo.py
"""
import io
import signal
import sys
from contextlib import redirect_stdout

from pyspark.sql import DataFrame, functions as F

from lakehouse import SILVER, open_catalog, read_table, spark_session


def skill_stacks(vacancies: DataFrame, size: int, min_salaries: int) -> DataFrame:
    exploded = vacancies.select("vacancy_id", "salary_net", F.explode("skills").alias("skill"))
    stacks = exploded.withColumnRenamed("skill", "skill_1")
    for i in range(2, size + 1):
        other = exploded.select("vacancy_id", F.col("skill").alias(f"skill_{i}"))
        stacks = stacks.join(other, "vacancy_id").where(F.col(f"skill_{i - 1}") < F.col(f"skill_{i}"))
    keys = [f"skill_{i}" for i in range(1, size + 1)]
    return (
        stacks.groupBy(*keys)
        .agg(
            F.count("*").alias("vacancies"),
            F.count("salary_net").alias("vacancies_with_salary"),
            F.percentile("salary_net", F.lit(0.5)).alias("median"),
        )
        .withColumn("median_salary", F.when(F.col("vacancies_with_salary") >= min_salaries, F.col("median")))
        .select(
            F.lit(size).alias("stack_size"),
            *[F.col(k) if k in keys else F.lit(None).cast("string").alias(k) for k in ("skill_1", "skill_2", "skill_3")],
            "vacancies", "vacancies_with_salary", "median_salary",
        )
    )


def broadcast_side_changed(df: DataFrame) -> bool:
    buffer = io.StringIO()
    with redirect_stdout(buffer):
        df.explain("formatted")
    return "BuildLeft" in buffer.getvalue().split("== Initial Plan ==")[0]


def main() -> None:
    spark = spark_session("rk1-ui-demo")
    try:
        if not spark.sparkContext.uiWebUrl.endswith(":4040"):
            sys.exit(f"Порт 4040 занят другим Spark, интерфейс поднялся на {spark.sparkContext.uiWebUrl} и с хоста не виден. Останови другой расчёт и запусти снова.")

        vacancies = read_table(spark, open_catalog().load_table(SILVER)).cache()
        pairs = skill_stacks(vacancies, size=2, min_salaries=10)
        pairs.explain("formatted")
        print("План показан, расчёта ещё не было. Spark UI: http://localhost:4040")
        if sys.stdin.isatty():
            input("Enter - запустить toArrow() ")

        result = pairs.toArrow()

        print(f"\nпар: {result.num_rows}")
        top = result.to_pandas().sort_values(["vacancies", "skill_1", "skill_2"], ascending=[False, True, True]).head(10)
        print(top[["skill_1", "skill_2", "vacancies", "vacancies_with_salary", "median_salary"]].to_string(index=False))
        if broadcast_side_changed(pairs):
            print("\nВНИМАНИЕ: AQE в этот раз разослал левую сторону соединения (BuildLeft), а screencast.md написан для правой. Нажми Ctrl+C и запусти ещё раз.")
        print("\nSpark UI открыт: http://localhost:4040, остановить - Ctrl+C", flush=True)
        signal.pause()
    except KeyboardInterrupt:
        print("\nостановлено")
    finally:
        spark.stop()


if __name__ == "__main__":
    main()
