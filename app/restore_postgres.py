"""Restore a trusted Store Organizer archive to a new, empty PostgreSQL schema."""
from __future__ import annotations

import argparse
import json
import zipfile

from psycopg import sql
from sqlalchemy import inspect

from .backup import PG_FORMAT, TABLES, pg_columns
from .database import database_backend, transaction
from .db import create_schema
from .metadata import APP_NAME


def restore_postgres(archive):
    if database_backend() != "postgresql":
        raise ValueError("Configurare un database PostgreSQL vuoto.")
    with zipfile.ZipFile(archive) as zf:
        manifest = json.loads(zf.read("manifest.json"))
        if (manifest.get("application") != APP_NAME or manifest.get("database_format") != PG_FORMAT
                or set(manifest.get("row_counts", {})) != set(TABLES)):
            raise ValueError("Archivio PostgreSQL incompatibile.")
        if len(set(zf.namelist())) != len(zf.namelist()) or zf.testzip() is not None:
            raise ValueError("Archivio duplicato o danneggiato.")
        with transaction() as conn:
            conn.exec_driver_sql("SELECT pg_advisory_xact_lock(1483310961)")
            if inspect(conn).get_table_names():
                raise ValueError("Ripristino annullato. Lo schema di destinazione contiene già tabelle.")
            create_schema()
            with conn.connection.driver_connection.cursor() as cur:
                for table in TABLES:
                    columns = pg_columns(conn, table)
                    statement = sql.SQL("COPY {} ({}) FROM STDIN WITH (FORMAT CSV, HEADER MATCH, ENCODING 'UTF8')").format(
                        sql.Identifier(table), sql.SQL(", ").join(map(sql.Identifier, columns))
                    )
                    with zf.open(f"database/postgresql/{table}.csv") as src:
                        with cur.copy(statement) as stream:
                            while chunk := src.read(65536):
                                stream.write(chunk)
                    if cur.rowcount != manifest["row_counts"][table]:
                        raise ValueError(f"Conteggio righe errato per {table}.")
                    if "id" in columns:
                        cur.execute(sql.SQL(
                            "SELECT setval(pg_get_serial_sequence(%s, 'id'), "
                            "GREATEST(COALESCE(max(id), 1), 1), max(id) IS NOT NULL) FROM {}"
                        ).format(sql.Identifier(table)), (table,))
    return manifest["row_counts"]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive")
    args = parser.parse_args()
    print(restore_postgres(args.archive))
