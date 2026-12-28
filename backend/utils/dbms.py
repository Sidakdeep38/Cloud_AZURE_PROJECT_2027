"""Azure SQL connections and user/blob database helpers.

Usage:  python manage_db.py setup
"""

import hashlib
import hmac
import os
import sys
import time
import urllib.request
from getpass import getpass
from pathlib import Path

from dotenv import load_dotenv
from mssql_python import connect

PROJECT_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT_ROOT / ".env", override=True)

TABLES = [
    """
    IF OBJECT_ID('dbo.user_credits', 'U') IS NULL
    CREATE TABLE dbo.user_credits (
        user_name     NVARCHAR(100) NOT NULL PRIMARY KEY,
        password_hash VARCHAR(200)  NOT NULL,
        created_at    DATETIME2     NOT NULL DEFAULT SYSUTCDATETIME(),
        ip_address    VARCHAR(45)   NULL
    )
    """,
    """
    IF OBJECT_ID('dbo.user_images', 'U') IS NULL
    CREATE TABLE dbo.user_images (
        blob_id   NVARCHAR(400) NOT NULL PRIMARY KEY,
        user_name NVARCHAR(100) NOT NULL
            REFERENCES dbo.user_credits (user_name)
    )
    """,
]


def braced(value):
    return "{" + value.replace("}", "}}") + "}"


def get_connection(attempts=4):
    env = os.environ
    text = (
        f"Server=tcp:{env['AZURE_SQL_SERVER']},1433;"
        f"Database={env['AZURE_SQL_DATABASE']};"
        f"UID={env['AZURE_SQL_USER']};"
        f"PWD={braced(env['AZURE_SQL_PASSWORD'])};"
        "Encrypt=yes;TrustServerCertificate=no;"
    )
    for attempt in range(1, attempts + 1):
        try:
            return connect(text)
        except Exception as error:
            if attempt == attempts:
                raise
            print(f"Connection failed ({error}). Retrying in 20 seconds...")
            time.sleep(20)


def hash_password(password, salt=None):
    salt = salt or os.urandom(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1)
    return f"{salt.hex()}:{digest.hex()}"


def password_matches(password, stored):
    salt = bytes.fromhex(stored.split(":")[0])
    return hmac.compare_digest(hash_password(password, salt), stored)


def public_ip():
    try:
        with urllib.request.urlopen("https://api.ipify.org", timeout=5) as reply:
            return reply.read().decode()
    except OSError:
        return None


def register_or_login(connection, user_name):
    cursor = connection.cursor()
    cursor.execute(
        "SELECT password_hash FROM dbo.user_credits WHERE user_name = ?",
        (user_name,),
    )
    row = cursor.fetchone()
    password = getpass("Password: ")

    if row:
        if not password_matches(password, row[0]):
            sys.exit("Wrong password.")
        print("Logged in.")
        return

    if len(password) < 8 or password != getpass("New user. Repeat password: "):
        sys.exit("Passwords must match and have at least 8 characters.")
    cursor.execute(
        "INSERT INTO dbo.user_credits (user_name, password_hash, ip_address) "
        "VALUES (?, ?, ?)",
        (user_name, hash_password(password), public_ip()),
    )
    connection.commit()
    print("User registered.")


def save_blob_id(connection, user_name, blob_id):
    connection.cursor().execute(
        "INSERT INTO dbo.user_images (user_name, blob_id) VALUES (?, ?)",
        (user_name, blob_id),
    )
    connection.commit()


def main():
    if len(sys.argv) != 3:
        sys.exit("Usage: python database.py <user_name> <blob_id>")
    user_name, blob_id = sys.argv[1], sys.argv[2]

    connection = get_connection()
    try:
        cursor = connection.cursor()
        for statement in TABLES:
            cursor.execute(statement)
        connection.commit()

        register_or_login(connection, user_name)
        save_blob_id(connection, user_name, blob_id)

        cursor.execute(
            "SELECT u.user_name, u.created_at, u.ip_address, i.blob_id "
            "FROM dbo.user_credits u "
            "JOIN dbo.user_images i ON i.user_name = u.user_name "
            "WHERE u.user_name = ?",
            (user_name,),
        )
        for row in cursor.fetchall():
            print(row[0], row[1], row[2], row[3])
    finally:
        connection.close()


if __name__ == "__main__":
    main()
