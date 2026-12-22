"""Phase 0 Iceberg round-trip on a LOCAL catalog (R2 Basin Catalog comes later, by your choice).

Writes a tiny table with PyIceberg, then reads it back with PyIceberg and with DuckDB.
"""  # what this file does

import datetime as dt  # dates for the test rows

import duckdb  # SQL engine with an Iceberg reader
import pyarrow as pa  # in-memory tables that PyIceberg writes

from canary.catalog import get_catalog  # the project's Iceberg catalog


def run() -> dict:  # write, read back two ways, and report
    catalog = get_catalog()  # same local SQLite catalog the pipeline uses
    catalog.create_namespace_if_not_exists("probe")  # a namespace is like a database schema
    data = pa.table({  # three test rows
        "day": pa.array([dt.date(2024, 1, d) for d in (1, 2, 3)], pa.date32()),  # dates
        "value": pa.array([1.0, 2.0, 3.0], pa.float64()),  # numbers that sum to 6
    })
    if catalog.table_exists("probe.roundtrip"):  # rerunning should start clean
        catalog.drop_table("probe.roundtrip")  # remove the old test table
    table = catalog.create_table("probe.roundtrip", schema=data.schema)  # new empty Iceberg table
    table.append(data)  # write the rows as one snapshot
    back = catalog.load_table("probe.roundtrip").scan().to_arrow()  # read it back through PyIceberg
    meta = table.metadata_location.removeprefix("file:///").removeprefix("file://")  # plain path for DuckDB
    con = duckdb.connect()  # an in-memory DuckDB
    con.execute("INSTALL iceberg")  # download the Iceberg extension once
    con.execute("LOAD iceberg")  # switch it on
    rows, total = con.execute("SELECT count(*), sum(value) FROM iceberg_scan(?)", [meta]).fetchone()  # read via DuckDB
    return {  # what we found
        "pyiceberg_rows": back.num_rows, "pyiceberg_sum": sum(back["value"].to_pylist()),  # PyIceberg view
        "duckdb_rows": rows, "duckdb_sum": total,  # DuckDB view
        "ok": back.num_rows == rows == 3 and total == 6.0,  # both agree with what we wrote
    }
