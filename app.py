import logging
import os
import socket

from dotenv import load_dotenv
from flask import Flask, redirect, render_template_string, request, url_for

load_dotenv()

from db import get_pool  # noqa: E402

logging.basicConfig(level=logging.INFO)
log = logging.getLogger(__name__)

app = Flask(__name__)

HTML_TEMPLATE = """
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>NTI DevOps Graduation Project - v2.0</title>
  <style>
    body {
      font-family: Arial, sans-serif;
      max-width: 720px;
      margin: 40px auto;
      padding: 0 20px;
      background: #f8fafc;
      color: #0f172a;
    }
    .card {
      background: #fff;
      padding: 24px;
      border-radius: 10px;
      box-shadow: 0 2px 8px rgba(0, 0, 0, 0.08);
      margin-bottom: 20px;
    }
    .badge {
      display: inline-block;
      background: #16a34a;
      color: #fff;
      padding: 4px 10px;
      border-radius: 999px;
      font-size: 13px;
    }
    input[type=text] {
      width: 72%;
      padding: 10px;
      border: 1px solid #cbd5e1;
      border-radius: 6px;
      font-size: 15px;
    }
    button {
      padding: 10px 18px;
      background: #2563eb;
      color: #fff;
      border: none;
      border-radius: 6px;
      font-size: 15px;
      cursor: pointer;
    }
    table { width: 100%; border-collapse: collapse; margin-top: 12px; }
    th, td { text-align: left; padding: 10px; border-bottom: 1px solid #e2e8f0; }
    th { background: #f1f5f9; }
  </style>
</head>
<body>
  <div class="card">
    <h2>NTI DevOps Graduation Project <span class="badge">v2.0 - Zero-Downtime Ready</span></h2>
    <p><strong>Served by Instance:</strong> {{ hostname }} | <strong>RDS PostgreSQL:</strong> {{ db_status }}</p>
    <form method="post" action="/">
      <input type="text" name="note" placeholder="Write a record to PostgreSQL RDS..." required>
      <button type="submit">Save to DB</button>
    </form>
  </div>
  <div class="card">
    <h3>Stored Records in PostgreSQL RDS (Read / Write Proof)</h3>
    <table>
      <tr><th>ID</th><th>Content</th><th>Created At (UTC)</th></tr>
      {% for row in rows %}
      <tr><td>{{ row[0] }}</td><td>{{ row[1] }}</td><td>{{ row[2] }}</td></tr>
      {% else %}
      <tr><td colspan="3">No records yet. Add one above!</td></tr>
      {% endfor %}
    </table>
  </div>
</body>
</html>
"""


def init_table(conn):
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS project_notes (
            id SERIAL PRIMARY KEY,
            content TEXT NOT NULL,
            created_at TIMESTAMPTZ DEFAULT NOW()
        )
        """
    )


@app.route("/", methods=["GET", "POST"])
def index():
    hostname = socket.gethostname()
    rows = []
    db_status = "Connected"
    try:
        with get_pool().connection(timeout=5) as conn:
            with conn.transaction():
                init_table(conn)
                if request.method == "POST":
                    note = request.form.get("note", "").strip()
                    if note:
                        conn.execute("INSERT INTO project_notes (content) VALUES (%s)", (note,))
                        return redirect(url_for("index"))
                rows = conn.execute(
                    "SELECT id, content, TO_CHAR(created_at AT TIME ZONE 'UTC', 'YYYY-MM-DD HH24:MI:SS') "
                    "FROM project_notes ORDER BY id DESC LIMIT 15"
                ).fetchall()
    except Exception as error:
        log.error("Database operation failed: %s", error)
        db_status = f"Error: {error}"

    return render_template_string(HTML_TEMPLATE, hostname=hostname, db_status=db_status, rows=rows)


@app.get("/healthz")
def healthz():
    return "OK", 200


@app.get("/db-check")
def db_check():
    try:
        with get_pool().connection(timeout=5) as conn:
            now = conn.execute("SELECT NOW()").fetchone()[0]
        return f"DB connection successful: {now}", 200
    except Exception as error:
        log.error("DB connection failed: %s", error)
        return "Database connection failed", 500


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 3000))
    log.info("App is running on port %s", port)
    app.run(host="0.0.0.0", port=port)
