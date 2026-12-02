"""Phase 0 Iceberg round-trip on a LOCAL catalog (R2 Basin Catalog comes later, by your choice).

Writes a tiny table with PyIceberg, then reads it back with PyIceberg and with DuckDB.
"""  # what this file does

import datetime as dt  # dates for the test rows

import duckdb  # SQL engine with an Iceberg reader
import pyarrow as pa  # in-memory tables that PyIceberg writes
from pyiceberg.catalog.sql import SqlCatalog  # an Iceberg catalog stored in a SQLite file

from canary.config import LOCAL_DIR  # .local/ folder (git-ignored)


def run() -> dict:  # write, read back two ways, and report
    warehouse = LOCAL_DIR / "warehouse"  # where Iceberg data and metadata files go
    warehouse.mkdir(parents=True, exist_ok=True)  # create it if missing
    catalog = SqlCatalog(  # the catalog keeps the pointer to each table's latest metadata file
        "local",  # a name for this catalog
        uri="sqlite:///" + (LOCAL_DIR / "catalog.db").as_posix(),  # SQLite file holding the pointers
        warehouse=warehouse.as_uri(),  # file:///... location for table files
        **{"py-io-impl": "pyiceberg.io.fsspec.FsspecFileIO"},  # PyIceberg's default reader mangles Windows paths
    )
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
