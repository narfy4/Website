from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

import psycopg
import pymysql
from dotenv import load_dotenv
from psycopg import sql

ROOT = Path(__file__).resolve().parents[1]
BACKUPS = ROOT / "backups"
MYSQL_BACKUP = BACKUPS / "formula1.sql"
POSTGRES_BACKUP = BACKUPS / "astronomy_db.dump"

MYSQL_HOST = "localhost"
MYSQL_PORT = 3306
MYSQL_USER = "root"
MYSQL_DATABASE = "formula1"

POSTGRES_HOST = "localhost"
POSTGRES_PORT = 5432
POSTGRES_USER = "postgres"
POSTGRES_DATABASE = "astronomy_db"


def find_executable(name: str, candidates: list[Path]) -> str:
    found = shutil.which(name)
    if found:
        return found
    for candidate in candidates:
        if candidate.is_file():
            return str(candidate)
    raise FileNotFoundError(
        f"Could not find {name}. Install the database command-line tools "
        "or add their bin directories to PATH."
    )


def mysql_table_count(connection) -> int:
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT COUNT(*)
            FROM information_schema.tables
            WHERE table_schema = %s
            """,
            (MYSQL_DATABASE,),
        )
        return int(cursor.fetchone()[0])


def restore_mysql(password: str) -> None:
    mysql_exe = find_executable(
        "mysql.exe",
        [Path(r"C:\Program Files\MySQL\MySQL Server 8.0\bin\mysql.exe")],
    )

    connection = pymysql.connect(
        host=MYSQL_HOST,
        port=MYSQL_PORT,
        user=MYSQL_USER,
        password=password,
        database="mysql",
        connect_timeout=10,
    )
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT SCHEMA_NAME FROM information_schema.SCHEMATA "
                "WHERE SCHEMA_NAME = %s",
                (MYSQL_DATABASE,),
            )
            exists = cursor.fetchone() is not None

        if exists:
            count = mysql_table_count(connection)
            if count:
                print(
                    f"MySQL database '{MYSQL_DATABASE}' already contains "
                    f"{count} tables; leaving it unchanged."
                )
                return
            print(
                f"MySQL database '{MYSQL_DATABASE}' exists but has no tables; "
                "restoring into that empty database."
            )
    finally:
        connection.close()

    env = os.environ.copy()
    env["MYSQL_PWD"] = password
    print(f"Restoring MySQL backup: {MYSQL_BACKUP}")
    with MYSQL_BACKUP.open("rb") as backup_file:
        result = subprocess.run(
            [
                mysql_exe,
                f"--host={MYSQL_HOST}",
                f"--port={MYSQL_PORT}",
                f"--user={MYSQL_USER}",
                "--default-character-set=utf8mb4",
            ],
            stdin=backup_file,
            env=env,
            check=False,
        )
    env.pop("MYSQL_PWD", None)
    if result.returncode:
        raise RuntimeError(
            f"MySQL restore failed with exit code {result.returncode}. "
            "The script did not drop or replace the database."
        )
    print("MySQL restore completed.")


def postgres_table_count(connection) -> int:
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT COUNT(*)
            FROM information_schema.tables
            WHERE table_schema = 'public'
              AND table_type = 'BASE TABLE'
            """
        )
        return int(cursor.fetchone()[0])


def restore_postgres(password: str) -> None:
    pg_bin = Path(r"C:\Program Files\PostgreSQL\18\bin")
    pg_restore = find_executable(
        "pg_restore.exe",
        [pg_bin / "pg_restore.exe"],
    )

    connection = psycopg.connect(
        host=POSTGRES_HOST,
        port=POSTGRES_PORT,
        user=POSTGRES_USER,
        password=password,
        dbname="postgres",
        connect_timeout=10,
        autocommit=True,
    )
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT 1 FROM pg_database WHERE datname = %s",
                (POSTGRES_DATABASE,),
            )
            exists = cursor.fetchone() is not None

            if not exists:
                cursor.execute(
                    sql.SQL("CREATE DATABASE {}").format(
                        sql.Identifier(POSTGRES_DATABASE)
                    )
                )
                print(f"Created PostgreSQL database '{POSTGRES_DATABASE}'.")
    finally:
        connection.close()

    # Inspect the target database separately; the admin connection above is
    # intentionally kept outside the database being restored.
    target_connection = psycopg.connect(
        host=POSTGRES_HOST,
        port=POSTGRES_PORT,
        user=POSTGRES_USER,
        password=password,
        dbname=POSTGRES_DATABASE,
        connect_timeout=10,
    )
    try:
        count = postgres_table_count(target_connection)
        if count:
            print(
                f"PostgreSQL database '{POSTGRES_DATABASE}' already contains "
                f"{count} tables; leaving it unchanged."
            )
            return
        print(
            f"PostgreSQL database '{POSTGRES_DATABASE}' is empty; restoring backup."
        )
    finally:
        target_connection.close()

    env = os.environ.copy()
    env["PGPASSWORD"] = password
    print(f"Restoring PostgreSQL backup: {POSTGRES_BACKUP}")
    result = subprocess.run(
        [
            pg_restore,
            "--no-owner",
            "--no-acl",
            "--exit-on-error",
            f"--host={POSTGRES_HOST}",
            f"--port={POSTGRES_PORT}",
            f"--username={POSTGRES_USER}",
            f"--dbname={POSTGRES_DATABASE}",
            str(POSTGRES_BACKUP),
        ],
        env=env,
        check=False,
    )
    env.pop("PGPASSWORD", None)
    if result.returncode:
        raise RuntimeError(
            f"PostgreSQL restore failed with exit code {result.returncode}. "
            "The script did not drop or replace the database."
        )
    print("PostgreSQL restore completed.")


def main() -> int:
    load_dotenv(ROOT / ".env")

    if not MYSQL_BACKUP.is_file():
        raise FileNotFoundError(f"Missing backup file: {MYSQL_BACKUP}")
    if not POSTGRES_BACKUP.is_file():
        raise FileNotFoundError(f"Missing backup file: {POSTGRES_BACKUP}")

    mysql_password = os.getenv("MYSQL_PASSWORD")
    postgres_password = os.getenv("POSTGRES_PASSWORD")
    if not mysql_password:
        raise RuntimeError("MYSQL_PASSWORD is missing from .env.")
    if not postgres_password:
        raise RuntimeError("POSTGRES_PASSWORD is missing from .env.")

    restore_mysql(mysql_password)
    restore_postgres(postgres_password)
    print("Database setup checks completed.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"\nDATABASE SETUP ERROR: {exc}", file=sys.stderr)
        raise SystemExit(1)
