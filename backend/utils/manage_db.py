"""Manage users and blob IDs using the project-root .env configuration.

python manage_db.py setup
python manage_db.py register <user> <password>
python manage_db.py add <user> <blob_id>
python manage_db.py get <user>
python manage_db.py update-blob <user> <old_blob_id> <new_blob_id>
python manage_db.py update-password <user>
python manage_db.py delete-blob <user> <blob_id>
python manage_db.py delete-user <user>
"""

import sys
from getpass import getpass

try:
    from .dbms import TABLES, get_connection, hash_password, password_matches, public_ip
except ImportError:
    from dbms import TABLES, get_connection, hash_password, password_matches, public_ip

# command: number of values it needs after the command name
COMMANDS = {
    "setup": 0,
    "register": 2,
    "add": 2,
    "get": 1,
    "update-blob": 3,
    "update-password": 1,
    "delete-blob": 2,
    "delete-user": 1,
}


def new_password():
    password = getpass("New password: ")
    if len(password) < 8 or password != getpass("Repeat password: "):
        sys.exit("Passwords must match and have at least 8 characters.")
    return hash_password(password)


def find_hash(cursor, user):
    cursor.execute(
        "SELECT password_hash FROM dbo.user_credits WHERE user_name = ?", (user,)
    )
    row = cursor.fetchone()
    return row[0] if row else None


def login(cursor, user):
    stored = find_hash(cursor, user)
    if not stored or not password_matches(getpass("Password: "), stored):
        sys.exit("Wrong user name or password.")


def run(cursor, command, args):
    if command == "setup":
        for statement in TABLES:
            cursor.execute(statement)
        return "Tables are ready."

    user = args[0]
    if command == "register":
        password = args[1]
        if len(password) < 8:
            sys.exit("Password must have at least 8 characters.")
        if find_hash(cursor, user):
            sys.exit("User name already exists in the database. Try another username.")
        cursor.execute(
            "INSERT INTO dbo.user_credits (user_name, password_hash, ip_address) "
            "VALUES (?, ?, ?)",
            (user, hash_password(password), public_ip()),
        )
        return "User registered."

    login(cursor, user)

    if command == "add":
        cursor.execute(
            "INSERT INTO dbo.user_images (user_name, blob_id) VALUES (?, ?)",
            (user, args[1]),
        )
        return "Blob ID added."

    if command == "get":
        cursor.execute(
            "SELECT created_at, ip_address FROM dbo.user_credits "
            "WHERE user_name = ?",
            (user,),
        )
        created, ip = cursor.fetchone()
        cursor.execute(
            "SELECT blob_id FROM dbo.user_images WHERE user_name = ?", (user,)
        )
        blobs = [row[0] for row in cursor.fetchall()]
        return f"User: {user}\nCreated: {created}\nIP: {ip}\nBlob IDs: {blobs}"

    if command == "update-password":
        cursor.execute(
            "UPDATE dbo.user_credits SET password_hash = ? WHERE user_name = ?",
            (new_password(), user),
        )
        return "Password updated."

    if command == "update-blob":
        cursor.execute(
            "UPDATE dbo.user_images SET blob_id = ? "
            "WHERE user_name = ? AND blob_id = ?",
            (args[2], user, args[1]),
        )
        return "Blob ID updated." if cursor.rowcount else "Blob ID not found."

    if command == "delete-blob":
        cursor.execute(
            "DELETE FROM dbo.user_images WHERE user_name = ? AND blob_id = ?",
            (user, args[1]),
        )
        return "Blob ID deleted." if cursor.rowcount else "Blob ID not found."

    # delete-user: the linked rows must go first
    if input(f"Type {user} to delete this user and their blob IDs: ") != user:
        sys.exit("Cancelled.")
    cursor.execute("DELETE FROM dbo.user_images WHERE user_name = ?", (user,))
    cursor.execute("DELETE FROM dbo.user_credits WHERE user_name = ?", (user,))
    return "User deleted."


def main():
    command, args = (sys.argv[1] if len(sys.argv) > 1 else ""), sys.argv[2:]
    if COMMANDS.get(command) != len(args):
        sys.exit(__doc__)

    connection = get_connection()
    try:
        message = run(connection.cursor(), command, args)
        connection.commit()
        print(message)
    finally:
        connection.close()


if __name__ == "__main__":
    main()
