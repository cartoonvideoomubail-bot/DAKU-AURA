import os
import json
import sqlite3
import secrets
import hashlib
import uuid
from datetime import datetime, timezone
from pathlib import Path

from flask import (
    Flask, request, redirect, session, render_template_string,
    send_from_directory, abort, url_for, flash
)
from werkzeug.utils import secure_filename

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "CHANGE_THIS_SECRET_KEY_FOR_LOCAL_USE")
app.config["MAX_CONTENT_LENGTH"] = 200 * 1024 * 1024
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "Daku@2026New")
DB_PATH = Path(os.environ.get("DAKU_DB_PATH", "daku_aura.db"))
UPLOAD_ROOT = Path("uploads")

PANELS = {
    "redmi-poco": {
        "title": "REDMI POCO PANEL",
        "description": "100% FULL MEN ID SELF ✅",
        "folder": "redmi-poco",
    },
    "all-device": {
        "title": "ALL DEVICE PANEL",
        "description": "100% FULL MEN ID SELF ✔️",
        "folder": "all-device",
    },
}

DURATION_OPTIONS = {
    "1h": ("1 Hour", 3600),
    "2h": ("2 Hours", 7200),
    "5h": ("5 Hours", 18000),
    "1d": ("1 Day", 86400),
    "2d": ("2 Days", 172800),
    "3d": ("3 Days", 259200),
    "4d": ("4 Days", 345600),
    "5d": ("5 Days", 432000),
    "6d": ("6 Days", 518400),
    "7d": ("7 Days", 604800),
}

for panel in PANELS.values():
    (UPLOAD_ROOT / panel["folder"]).mkdir(parents=True, exist_ok=True)


def now_text():
    return datetime.now(timezone.utc).astimezone().strftime("%d %b %Y")


def key_hash(raw_key):
    return hashlib.sha256(raw_key.encode("utf-8")).hexdigest()


def db_connect():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with db_connect() as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS licenses (
                key_hash TEXT PRIMARY KEY,
                key_preview TEXT NOT NULL,
                created_at TEXT NOT NULL,
                active INTEGER NOT NULL DEFAULT 1,
                device_limit INTEGER NOT NULL DEFAULT 1,
                expires_at TEXT
            )
        """)
        # Upgrade databases created by an earlier version.
        license_columns = {r["name"] for r in db.execute("PRAGMA table_info(licenses)").fetchall()}
        if "expires_at" not in license_columns:
            db.execute("ALTER TABLE licenses ADD COLUMN expires_at TEXT")
        db.execute("""
            CREATE TABLE IF NOT EXISTS activations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                key_hash TEXT NOT NULL,
                profile_id TEXT NOT NULL,
                created_at TEXT NOT NULL,
                UNIQUE(key_hash, profile_id),
                FOREIGN KEY(key_hash) REFERENCES licenses(key_hash)
            )
        """)
        # One-time import of older licenses.json files.
        old_file = Path("licenses.json")
        marker = db.execute(
            "SELECT value FROM app_meta WHERE name='legacy_imported'"
        ).fetchone() if db.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='app_meta'"
        ).fetchone() else None
        db.execute("CREATE TABLE IF NOT EXISTS app_meta (name TEXT PRIMARY KEY, value TEXT)")
        already = db.execute(
            "SELECT value FROM app_meta WHERE name='legacy_imported'"
        ).fetchone()
        if old_file.exists() and not already:
            try:
                old = json.loads(old_file.read_text(encoding="utf-8"))
                for raw, enabled in old.items():
                    if isinstance(raw, str) and raw:
                        db.execute(
                            "INSERT OR IGNORE INTO licenses "
                            "(key_hash,key_preview,created_at,active,device_limit) VALUES (?,?,?,?,?)",
                            (key_hash(raw), raw[:12] + "...", now_text(), 1 if enabled else 0, 0)
                        )
            except (ValueError, OSError):
                pass
            db.execute(
                "INSERT OR REPLACE INTO app_meta(name,value) VALUES('legacy_imported','yes')"
            )


init_db()


STYLE = """
<meta name="viewport" content="width=device-width,initial-scale=1">
<style>
:root{color-scheme:dark}
*{box-sizing:border-box}
body{margin:0;background:#070d1c;color:#edf3ff;font-family:Arial,sans-serif}
a{color:#76b2ff;text-decoration:none}
.top{height:76px;border-bottom:1px solid #1b2941;display:flex;align-items:center;
justify-content:space-between;padding:0 22px;background:#080f20}
.brand{font-size:20px;font-weight:800;letter-spacing:2px}
.logo{display:inline-grid;place-items:center;width:48px;height:48px;border-radius:15px;
background:#122443;border:1px solid #29436d;margin-right:12px;color:#9bc5ff}
.nav{display:flex;gap:10px;padding:14px 22px;border-bottom:1px solid #1b2941}
.nav a{padding:15px 18px;border-radius:14px;color:#a9b8d0}
.nav a.selected{background:#14243e;color:#eaf3ff;border:1px solid #253c60}
main{max-width:760px;width:calc(100% - 24px);margin:28px auto;padding:0 12px}
.crumb{color:#8092b1;font-size:12px;font-weight:bold;letter-spacing:2px;margin-bottom:24px}
h1{font-size:34px;margin:0 0 10px}
.sub{color:#8796b0;margin:0 0 28px}
label{display:block;color:#9eacc4;font-size:13px;margin:18px 0 8px}
select,input{width:100%;background:#101b30;color:#eef4ff;border:1px solid #263754;
padding:15px;border-radius:12px;font-size:15px}
button,.btn{border:0;border-radius:12px;padding:14px 18px;background:#2878ed;color:white;
font-weight:bold;font-size:14px;cursor:pointer;display:inline-block;text-align:center}
button.full,.btn.full{width:100%;margin-top:14px}
button.secondary{background:#1a2a45;border:1px solid #2a4164}
button.danger{background:#8e3044}
.cards{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:16px;margin:28px 0}
.card{background:#101b30;border:1px solid #202f49;border-radius:17px;padding:22px}
.metric-label{color:#91a0ba;font-size:13px}
.metric{font-size:28px;font-weight:bold;margin:14px 0 8px}
.hint{font-size:12px;color:#788aa7;line-height:1.5}
.green{color:#5dd7a6}
.blue{color:#83baff}
.table-wrap{overflow-x:auto;background:#101b30;border:1px solid #202f49;border-radius:17px}
table{border-collapse:collapse;width:100%;min-width:0;table-layout:fixed}\nth{text-align:left;color:#8092ad;font-size:10px;letter-spacing:1px;background:#0d1729}\nth,td{padding:10px 8px;border-bottom:1px solid #1e2b42;font-size:12px;vertical-align:middle;overflow-wrap:anywhere}
td{color:#dce7fa}
.pill{display:inline-block;padding:7px 12px;border-radius:30px;background:#12352f;color:#6ee0b0;font-size:12px}
.pill.off{background:#3b202b;color:#ff9bad}
.actions{display:flex;gap:8px;flex-wrap:wrap}
.actions form{margin:0}
.actions button{padding:9px 12px;font-size:12px}
.small{font-size:12px;color:#8495b0}
.key{font-family:monospace;overflow-wrap:anywhere}
.notice{padding:14px;background:#142b49;border:1px solid #2c5485;border-radius:12px;margin:15px 0}
.panel-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}
.panel-item{background:#14243d;padding:18px;border-radius:14px}
.file{padding:14px;background:#14243d;border-radius:12px;margin:12px 0;overflow-wrap:anywhere}
footer{text-align:center;color:#74839b;background:#111722;padding:15px;font-size:12px;margin-top:45px}
@media(max-width:650px){main{padding:0 14px;margin:22px auto}.top{padding:0 14px}.nav{padding:10px 14px}
h1{font-size:29px}.cards{grid-template-columns:1fr;gap:10px}.card{padding:18px}.panel-grid{grid-template-columns:1fr}}
</style>
"""


def get_license_rows():
    with db_connect() as db:
        rows = db.execute("""
            SELECT l.*, COUNT(a.id) AS used_profiles
            FROM licenses l LEFT JOIN activations a ON a.key_hash=l.key_hash
            GROUP BY l.key_hash ORDER BY l.created_at DESC
        """).fetchall()
    return rows


def get_license(raw_hash):
    with db_connect() as db:
        return db.execute("SELECT * FROM licenses WHERE key_hash=?", (raw_hash,)).fetchone()


def panel_files(panel_id):
    folder = UPLOAD_ROOT / PANELS[panel_id]["folder"]
    folder.mkdir(parents=True, exist_ok=True)
    return sorted(
        [{"name": p.name, "size": p.stat().st_size} for p in folder.iterdir()
         if p.is_file() and not p.name.startswith(".")],
        key=lambda x: x["name"].lower()
    )


@app.route("/", methods=["GET", "POST"])
def home():
    msg = ""
    if request.method == "POST":
        raw = request.form.get("key", "").strip()
        hashed = key_hash(raw)
        row = get_license(hashed)
        if row and row["active"]:
            expiry = row["expires_at"]
            if expiry and datetime.now(timezone.utc) >= datetime.fromisoformat(expiry):
                with db_connect() as db:
                    db.execute("UPDATE licenses SET active=0 WHERE key_hash=?", (hashed,))
                row = None
            if row is None:
                msg = "License key expired. Contact the administrator."
            else:
                profile_id = request.cookies.get("daku_profile") or str(uuid.uuid4())
                with db_connect() as db:
                    existing = db.execute(
                        "SELECT id FROM activations WHERE key_hash=? AND profile_id=?",
                        (hashed, profile_id)
                    ).fetchone()
                    count = db.execute(
                        "SELECT COUNT(*) AS n FROM activations WHERE key_hash=?", (hashed,)
                    ).fetchone()["n"]
                    limit = row["device_limit"]
                    if not existing and limit != 0 and count >= limit:
                        msg = "Device limit reached. Contact the administrator."
                    else:
                        db.execute(
                            "INSERT OR IGNORE INTO activations(key_hash,profile_id,created_at) VALUES(?,?,?)",
                            (hashed, profile_id, now_text())
                        )
                        session["user"] = True
                        session["license_hash"] = hashed
                        response = redirect("/dashboard")
                        response.set_cookie("daku_profile", profile_id, max_age=60*60*24*365)
                        return response
        else:
            msg = "Invalid or Disabled License Key"
    return render_template_string(STYLE + """
    <div class="top"><div class="brand"><span class="logo">DA</span> DAKU AURA</div></div>
    <main><div class="card"><h1>DAKU AURA</h1><p class="sub">License Key Login</p>
    <form method="post"><label>LICENSE KEY</label>
    <input name="key" placeholder="Enter License Key" required>
    <button class="full">Open VPS Panel</button></form>
    <p class="small">{{msg}}</p><p><a href="/admin">Admin Login</a></p></div></main>
    """, msg=msg)


@app.route("/dashboard")
def dashboard():
    if not (session.get("user") or session.get("admin")):
        return redirect("/")
    return render_template_string(STYLE + """
    <div class="top"><div class="brand"><span class="logo">DA</span> DAKU AURA</div>
    <a href="/logout">Logout ↗</a></div><main>
    <div class="crumb">DAKU AURA / OVERVIEW</div><h1>Overview</h1>
    <p class="sub">Welcome to your DAKU AURA control panel.</p>
    <div class="panel-grid">
    {% for pid,p in panels.items() %}<div class="panel-item"><a href="{{url_for('file_panel',panel_id=pid)}}"><b>{{p.title}}</b><p class="small">{{p.description}}</p>Open File List</a></div>{% endfor %}
    </div><p><a href="/admin">Admin Panel</a></p></main>
    """, panels=PANELS)


@app.route("/admin", methods=["GET", "POST"])
def admin():
    msg = ""
    if request.method == "POST":
        if secrets.compare_digest(request.form.get("password", ""), ADMIN_PASSWORD):
            session["admin"] = True
            return redirect("/manage")
        msg = "Wrong password"
    return render_template_string(STYLE + """
    <div class="top"><div class="brand"><span class="logo">DA</span> DAKU AURA</div></div>
    <main><div class="crumb">ADMINISTRATION / LOGIN</div><div class="card">
    <h1>Admin Login</h1><p class="sub">Sign in to manage DAKU AURA licenses.</p>
    <form method="post"><label>ADMIN PASSWORD</label>
    <input type="password" name="password" placeholder="Admin Password" required>
    <button class="full">Admin Login</button></form><p class="small">{{msg}}</p></div></main>
    """, msg=msg)


@app.route("/manage", methods=["GET", "POST"])
def manage():
    if not session.get("admin"):
        return redirect("/admin")
    message = ""
    new_key = session.pop("new_key_once", None)
    if request.method == "POST":
        action = request.form.get("action")
        raw_hash = request.form.get("key_hash", "")
        if action == "create":
            duration_choice = request.form.get("duration", "1d")
            duration_label, duration_seconds = DURATION_OPTIONS.get(duration_choice, DURATION_OPTIONS["1d"])
            limit_choice = request.form.get("device_limit", "1")
            try:
                device_limit = int(limit_choice)
            except (TypeError, ValueError):
                device_limit = 1
            if not 1 <= device_limit <= 10:
                device_limit = 1
            expires_at = datetime.now(timezone.utc).timestamp() + duration_seconds
            expires_text = datetime.fromtimestamp(expires_at, timezone.utc).isoformat()
            raw_key = "DAKU-" + secrets.token_hex(6).upper()
            with db_connect() as db:
                db.execute(
                    "INSERT INTO licenses(key_hash,key_preview,created_at,active,device_limit,expires_at) VALUES(?,?,?,?,?,?)",
                    (key_hash(raw_key), raw_key[:12] + "...", now_text(), 1, device_limit, expires_text)
                )
            session["new_key_once"] = raw_key
            return redirect("/manage")
        elif action == "toggle":
            with db_connect() as db:
                db.execute("UPDATE licenses SET active=CASE active WHEN 1 THEN 0 ELSE 1 END WHERE key_hash=?", (raw_hash,))
            message = "License status updated."
        elif action == "delete":
            with db_connect() as db:
                db.execute("DELETE FROM activations WHERE key_hash=?", (raw_hash,))
                db.execute("DELETE FROM licenses WHERE key_hash=?", (raw_hash,))
            message = "License deleted."
        elif action == "revoke":
            activation_id = request.form.get("activation_id", "")
            with db_connect() as db:
                db.execute("DELETE FROM activations WHERE id=?", (activation_id,))
            message = "Browser activation removed."
        elif action == "limit":
            limit_choice = request.form.get("device_limit", "1")
            with db_connect() as db:
                db.execute("UPDATE licenses SET device_limit=? WHERE key_hash=?",
                           (LIMIT_OPTIONS.get(limit_choice, 1), raw_hash))
            message = "Device limit updated."

    rows = get_license_rows()
    total = len(rows)
    active = sum(1 for row in rows if row["active"])
    return render_template_string(STYLE + """
    <div class="top"><div class="brand"><span class="logo">DA</span> DAKU AURA</div>
    <a href="/admin-logout">↗</a></div>
    <nav class="nav"><a href="/manage" class="selected">⚿ &nbsp; License keys</a>
    <a href="/dashboard">⌁ &nbsp; Overview</a></nav>
    <main><div class="crumb">ADMINISTRATION / LICENSES</div>
    <h1>License keys</h1><p class="sub">Create and manage access for DAKU AURA users.</p>
    {% if new_key %}<div class="notice"><b>New license key — copy it now:</b><p class="key">{{new_key}}</p>
    <p class="hint">The full key is shown only once. It is not stored in readable form.</p></div>{% endif %}
    {% if message %}<div class="notice">{{message}}</div>{% endif %}
    <form method="post"><input type="hidden" name="action" value="create">
    <label>New key validity duration</label><select name="duration">
    <option value="1h">1 Hour</option><option value="2h">2 Hours</option>
    <option value="5h">5 Hours</option><option value="1d" selected>1 Day</option>
    <option value="2d">2 Days</option><option value="3d">3 Days</option>
    <option value="4d">4 Days</option><option value="5d">5 Days</option>
    <option value="6d">6 Days</option><option value="7d">7 Days</option></select>
    <label>Device Limit</label><select name="device_limit">
    <option value="1" selected>1 Device</option>
    <option value="2">2 Devices</option>
    <option value="3">3 Devices</option>
    <option value="4">4 Devices</option>
    <option value="5">5 Devices</option>
    <option value="6">6 Devices</option>
    <option value="7">7 Devices</option>
    <option value="8">8 Devices</option>
    <option value="9">9 Devices</option>
    <option value="10">10 Devices</option>
    </select>
    <button class="full">＋ &nbsp; Create license key</button></form>
    <p class="hint">Limits count saved browser profiles, not physical hardware. Clearing browser storage may count as a new profile.</p>
    <div class="cards">
      <div class="card"><div class="metric-label">Total keys</div><div class="metric">{{total}}</div><div class="hint">Stored in the managed database</div></div>
      <div class="card"><div class="metric-label">Active keys</div><div class="metric green">{{active}}</div><div class="hint">Can sign in now</div></div>
      <div class="card"><div class="metric-label">Storage</div><div class="metric blue">▤ Persistent</div><div class="hint">SQLite database survives app restarts on the same persistent filesystem</div></div>
    </div>
    <div class="table-wrap"><table><thead><tr><th colspan="5" style="font-size:16px;color:#edf3ff">All license keys</th></tr>
    <tr><th>LICENSE KEY</th><th>CREATED</th><th>STATUS</th><th>BROWSER USE</th><th>ACTIONS</th></tr></thead><tbody>
    {% for row in rows %}<tr>
    <td data-label="LICENSE KEY"><span class="key">{{row.key_preview}}</span><br><span class="hint">SHA-256 hash stored</span></td>
    <td data-label="CREATED">{{row.created_at}}</td><td data-label="STATUS">{% if row.active %}<span class="pill">● Active</span>{% else %}<span class="pill off">● Disabled</span>{% endif %}</td>
    <td data-label="VALIDITY / USE"><b>{{row.used_profiles}} profiles</b><br>
    <span class="hint">Valid until:</span><br>
    {% if row.expires_at %}{{row.expires_at[:16].replace("T"," ")}} UTC{% else %}No expiry set{% endif %}
    <br><a href="/activations/{{row.key_hash}}">Manage activations</a></td>
    <td data-label="ACTIONS"><div class="actions"><form method="post"><input type="hidden" name="key_hash" value="{{row.key_hash}}">
    <button name="action" value="toggle" class="secondary">{% if row.active %}Disable{% else %}Enable{% endif %}</button></form>
    <form method="post" onsubmit="return confirm('Delete this license key?')"><input type="hidden" name="key_hash" value="{{row.key_hash}}">
    <button name="action" value="delete" class="danger">Delete</button></form></div></td></tr>
    {% else %}<tr><td colspan="5">No license keys yet.</td></tr>{% endfor %}
    </tbody></table></div>
    <p style="margin-top:24px"><a href="/dashboard">← Overview</a>　·　<a href="/admin-logout">Admin Logout</a></p>
    </main><footer>● DAKU AURA · License Management</footer>
    """, rows=rows, total=total, active=active, message=message, new_key=new_key)


@app.route("/activations/<license_hash>")
def activations(license_hash):
    if not session.get("admin"):
        return redirect("/admin")
    row = get_license(license_hash)
    if not row:
        abort(404)
    with db_connect() as db:
        uses = db.execute(
            "SELECT * FROM activations WHERE key_hash=? ORDER BY id DESC", (license_hash,)
        ).fetchall()
    return render_template_string(STYLE + """
    <div class="top"><div class="brand"><span class="logo">DA</span> DAKU AURA</div></div>
    <main><div class="crumb">ADMINISTRATION / LICENSES / ACTIVATIONS</div>
    <h1>Manage activations</h1><p class="sub">{{row.key_preview}} · {{uses|length}} browser profiles</p>
    {% for use in uses %}<div class="card"><b>Browser profile {{loop.index}}</b>
    <p class="small">Activated: {{use.created_at}}</p><form method="post" action="/manage">
    <input type="hidden" name="action" value="revoke"><input type="hidden" name="activation_id" value="{{use.id}}">
    <button class="danger">Remove activation</button></form></div>
    {% else %}<div class="card">No browser activations yet.</div>{% endfor %}
    <a href="/manage">← Back to License keys</a></main>
    """, row=row, uses=uses)


@app.route("/panel/<panel_id>", methods=["GET", "POST"])
def file_panel(panel_id):
    if panel_id not in PANELS:
        abort(404)
    if not (session.get("user") or session.get("admin")):
        return redirect("/")
    panel = PANELS[panel_id]
    folder = UPLOAD_ROOT / panel["folder"]
    msg = ""
    if request.method == "POST":
        if not session.get("admin"):
            abort(403)
        uploaded = request.files.get("file")
        if uploaded and uploaded.filename:
            safe = secure_filename(uploaded.filename)
            if safe:
                target = folder / safe
                if target.exists():
                    target = folder / (target.stem + "-" + secrets.token_hex(3) + target.suffix)
                uploaded.save(target)
                msg = "Uploaded: " + target.name
            else:
                msg = "Invalid filename."
        else:
            msg = "Choose a file first."
    return render_template_string(STYLE + """
    <div class="top"><div class="brand"><span class="logo">DA</span> DAKU AURA</div></div>
    <main><h1>{{panel.title}}</h1><p class="sub">{{panel.description}}</p>
    {% if is_admin %}<div class="card"><h3>Upload file</h3><form method="post" enctype="multipart/form-data">
    <input type="file" name="file" required><button class="full">UPLOAD FILE</button></form>{{msg}}</div>{% endif %}
    <div class="card"><h3>Available Files</h3>{% for f in files %}<div class="file"><b>{{f.name}}</b>
    <p class="small">{{(f.size/1024/1024)|round(2)}} MB</p><a class="btn full" href="{{url_for('download_file',panel_id=panel_id,filename=f.name)}}">DOWNLOAD</a>
    {% if is_admin %}<form method="post" action="{{url_for('delete_file',panel_id=panel_id,filename=f.name)}}" onsubmit="return confirm('Delete this file?')">
    <button class="danger full">DELETE FILE</button></form>{% endif %}</div>{% else %}<p class="small">No files uploaded yet.</p>{% endfor %}</div>
    <a href="/dashboard">← Dashboard</a></main>
    """, panel=panel, panel_id=panel_id, files=panel_files(panel_id),
       is_admin=bool(session.get("admin")), msg=msg)


@app.route("/download/<panel_id>/<path:filename>")
def download_file(panel_id, filename):
    if panel_id not in PANELS:
        abort(404)
    if not (session.get("user") or session.get("admin")):
        return redirect("/")
    return send_from_directory(UPLOAD_ROOT / PANELS[panel_id]["folder"], filename, as_attachment=True)


@app.route("/delete/<panel_id>/<path:filename>", methods=["POST"])
def delete_file(panel_id, filename):
    if not session.get("admin"):
        abort(403)
    if panel_id not in PANELS:
        abort(404)
    target = UPLOAD_ROOT / PANELS[panel_id]["folder"] / secure_filename(filename)
    if target.is_file():
        target.unlink()
    return redirect(url_for("file_panel", panel_id=panel_id))


@app.route("/logout")
def logout():
    session.clear()
    return redirect("/")


@app.route("/admin-logout")
def admin_logout():
    session.pop("admin", None)
    return redirect("/admin")


@app.errorhandler(413)
def too_large(_error):
    return "File is too large. Maximum upload size is 200 MB.", 413


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", "5000")))
