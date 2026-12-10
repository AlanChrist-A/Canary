"""Q3 benchmark: the M6 Monte Carlo in PySpark, run inside the canary-spark Docker image.

Run (the canary bench command does this for you):
  spark-submit bench/spark_mc.py INPUTS.npz N_SCENARIOS RUNS [--tuned] [--hold SECONDS]
It prints the same lines as the host engines: WARM <s>, RUN <s> (x RUNS), RESULT <var99> <es975>, PEAK <bytes>.
"""  # what this file does

import sys  # command-line arguments
import time  # wall-clock timing

import numpy as np  # random shocks per partition
import pyarrow as pa  # batches passed between the JVM and Python
from pyspark.sql import SparkSession  # the entry point to Spark
from pyspark.sql import functions as F  # column functions (avg, col)

SEED = 42  # same seed as the risk engine
REL_ERR = 1e-4  # approxQuantile rank error (1 in 10,000)


def peak_bytes() -> int:  # most memory this container has used so far
    for path in ("/sys/fs/cgroup/memory.peak", "/sys/fs/cgroup/memory/memory.max_usage_in_bytes"):  # cgroup v2, v1
        try:  # the file may not exist on this kernel
            return int(open(path).read())  # bytes
        except OSError:  # try the next one
            pass  # keep looking
    return -1  # unknown


def losses(spark, chol: np.ndarray, v: np.ndarray, nu: float, n: int, tuned: bool):  # DataFrame of n scenario losses
    k = len(v)  # number of assets
    scale = np.sqrt((nu - 2) / nu)  # makes the t shocks unit-variance
    parts = spark.sparkContext.defaultParallelism  # one slice per core

    def gen(batches):  # runs on the workers: ids in, losses out
        for b in batches:  # one Arrow batch of scenario ids
            ids = b.column(0).to_numpy()  # scenario numbers in this batch
            rng = np.random.default_rng([SEED, int(ids[0])])  # seeded by the first id, so reruns repeat
            z = rng.standard_normal((len(ids), k)) @ chol.T  # correlated bell-curve moves
            w = rng.chisquare(nu, size=(len(ids), 1)) / nu  # one "how wild is today" draw per scenario
            loss = -((z / np.sqrt(w) * scale) * v).sum(axis=1)  # revalue every holding, then add up
            yield pa.RecordBatch.from_arrays([pa.array(loss)], ["loss"])  # back to Spark

    df = spark.range(n, numPartitions=parts).mapInArrow(gen, "loss double")  # generate + revalue
    return df.cache() if tuned else df  # tuned: keep the losses so the second pass does not redo them


def once(spark, chol, v, nu, n, tuned) -> tuple[float, float, float]:  # (seconds, VaR 99, ES 97.5)
    t0 = time.perf_counter()  # start the clock
    df = losses(spark, chol, v, nu, n, tuned)  # the scenario losses (lazy)
    q99, q975 = df.approxQuantile("loss", [0.99, 0.975], REL_ERR)  # pass 1: the two cut-offs
    es = df.filter(F.col("loss") >= q975).agg(F.avg("loss")).first()[0]  # pass 2: mean beyond VaR 97.5
    if tuned:  # cached data must be freed before the next run
        df.unpersist()  # release the memory
    return time.perf_counter() - t0, q99, es  # time and the two numbers


def main() -> None:  # parse arguments, warm up, time the runs
    path, n, runs = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])  # inputs, scenarios, timed runs
    tuned = "--tuned" in sys.argv  # apply the bottleneck fix
    hold = int(sys.argv[sys.argv.index("--hold") + 1]) if "--hold" in sys.argv else 0  # keep the UI open
    d = np.load(path)  # chol, v, nu written by canary.bench
    chol, v, nu = d["chol"], d["v"], float(d["nu"])  # unpack
    spark = (  # local Spark using every core of the Docker VM
        SparkSession.builder.master("local[*]").appName(f"canary-q3-n{n}-k{len(v)}")  # name shown in the UI
        .config("spark.driver.memory", "1536m")  # JVM heap; Python workers live outside it
        .config("spark.ui.showConsoleProgress", "false")  # no progress bars in the output
        .getOrCreate()  # start Spark
    )
    spark.sparkContext.setLogLevel("ERROR")  # only real errors
    sec, var, es = once(spark, chol, v, nu, n, tuned)  # warm-up run (not reported)
    print(f"WARM {sec}", flush=True)  # tells the parent the warm-up finished in time
    for _ in range(runs):  # the timed runs
        sec, var, es = once(spark, chol, v, nu, n, tuned)  # one run
        print(f"RUN {sec}", flush=True)  # its wall time
    print(f"RESULT {var} {es}", flush=True)  # numbers from the last run
    print(f"PEAK {peak_bytes()}", flush=True)  # container peak memory
    time.sleep(hold)  # leave the Spark UI up for inspection
    spark.stop()  # shut Spark down


if __name__ == "__main__":  # run as a script
    main()  # go
