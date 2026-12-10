# Spark image for the Q3 benchmark: the pinned Spark 4.1.4 image plus the two Python packages the job needs.
# Build once: docker build -f docker/spark.Dockerfile -t canary-spark:4.1.4 docker
FROM apache/spark:4.1.4-python3
# root is needed to install packages; the image's default user cannot write to site-packages
USER root
# NumPy draws the shocks; PyArrow moves batches between the JVM and Python; mapInArrow also requires pandas
RUN pip install --no-cache-dir numpy==2.2.6 pyarrow==21.0.0 pandas==2.3.3
# go back to the image's normal non-root user (uid 185 = spark)
USER 185
