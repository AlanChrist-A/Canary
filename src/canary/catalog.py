"""Open Canary's Iceberg catalog. Today a local SQLite catalog; later the R2 Basin Catalog (ADR 0004)."""  # what this file does

from pathlib import Path  # file paths

from pyiceberg.catalog.sql import SqlCatalog  # an Iceberg catalog kept in a SQLite file

from canary.config import STORE_DIR  # default store folder


def get_catalog(store: Path | None = None) -> SqlCatalog:  # open (and create if needed) the catalog
    store = Path(store or STORE_DIR)  # where the catalog and table files live
    (store / "warehouse").mkdir(parents=True, exist_ok=True)  # folder for Iceberg data + metadata files
    catalog = SqlCatalog(  # the catalog stores a pointer to each table's newest metadata file
        "canary",  # catalog name
        uri="sqlite:///" + (store / "catalog.db").as_posix(),  # the SQLite file
        warehouse=(store / "warehouse").as_uri(),  # file:///... where tables are written
        **{"py-io-impl": "pyiceberg.io.fsspec.FsspecFileIO"},  # needed for Windows paths (found in Phase 0)
    )
    catalog.create_namespace_if_not_exists("bronze")  # raw-layer tables live in the "bronze" namespace
    return catalog  # ready to use
