import hmac
import ipaddress
import os
import sqlite3
import subprocess

from flask import Flask, jsonify, request

app = Flask(__name__)
app.config["DATABASE"] = "users.db"


SEED_USERS = [
    ("alice", "admin"),
    ("bob", "developer"),
    ("carol", "viewer"),
]


def get_db():
    conn = sqlite3.connect(app.config["DATABASE"])
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_db()
    try:
        with conn:
            conn.execute("DROP TABLE IF EXISTS users")
            conn.execute(
                "CREATE TABLE users ("
                "id INTEGER PRIMARY KEY AUTOINCREMENT, "
                "name TEXT NOT NULL, "
                "role TEXT NOT NULL)"
            )
            conn.executemany(
                "INSERT INTO users (name, role) VALUES (?, ?)", SEED_USERS
            )
    finally:
        conn.close()


@app.get("/health")
def health():
    return jsonify(status="ok"), 200


@app.get("/users")
def list_users():
    name = request.args.get("name")
    conn = get_db()
    try:
        if name:
            rows = conn.execute(
                "SELECT id, name, role FROM users WHERE name = ?", (name,)
            ).fetchall()
        else:
            rows = conn.execute("SELECT id, name, role FROM users").fetchall()
    finally:
        conn.close()
    return jsonify([dict(row) for row in rows])


@app.get("/users/<int:user_id>")
def get_user(user_id):
    conn = get_db()
    try:
        row = conn.execute(
            "SELECT id, name, role FROM users WHERE id = ?", (user_id,)
        ).fetchone()
    finally:
        conn.close()
    if row is None:
        return jsonify(error="not found"), 404
    return jsonify(dict(row))


@app.get("/search")
def search_users():
    q = request.args.get("q", "")
    escaped = q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    conn = get_db()
    try:
        rows = conn.execute(
            "SELECT id, name, role FROM users WHERE name LIKE ? ESCAPE '\\'",
            (f"%{escaped}%",),
        ).fetchall()
    finally:
        conn.close()
    return jsonify([dict(row) for row in rows])


@app.get("/ping")
def ping():
    host = request.args.get("host", "127.0.0.1")
    try:
        ip = ipaddress.IPv4Address(host)
    except ValueError:
        return jsonify(error="invalid host"), 400
    result = subprocess.run(
        ["ping", "-c", "1", str(ip)], capture_output=True, text=True, timeout=5
    )
    return jsonify(returncode=result.returncode, output=result.stdout)


@app.delete("/admin/users/<int:user_id>")
def delete_user(user_id):
    expected = os.environ.get("ADMIN_TOKEN")
    if not expected:
        return jsonify(error="admin API disabled"), 503
    provided = request.headers.get("X-Admin-Token", "")
    if not hmac.compare_digest(provided.encode(), expected.encode()):
        return jsonify(error="unauthorized"), 401
    conn = get_db()
    try:
        with conn:
            cursor = conn.execute("DELETE FROM users WHERE id = ?", (user_id,))
    finally:
        conn.close()
    if cursor.rowcount == 0:
        return jsonify(error="not found"), 404
    return jsonify(deleted=user_id)


init_db()
