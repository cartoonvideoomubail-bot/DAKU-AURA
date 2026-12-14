
import os
import json
import secrets
from functools import wraps
from flask import Flask, request, redirect, session, render_template_string

app = Flask(__name__)
app.secret_key = os.environ["SECRET_KEY"]
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "DakuNew2026")
DATA_FILE = os.path.join(os.path.dirname(__file__), "licenses.json")

def load_keys():
    with open(DATA_FILE, "r") as f:
        return json.load(f)

def save_keys(keys):
    temp = DATA_FILE + ".tmp"
    with open(temp, "w") as f:
        json.dump(keys, f, indent=4)
    os.replace(temp, DATA_FILE)

def admin_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get("admin"):
            return redirect("/login")
        return fn(*args, **kwargs)
    return wrapper

STYLE = """
<style>
body{background:#071225;color:white;font-family:Arial;padding:20px}
.card{background:#122541;padding:20px;border-radius:14px;margin:15px auto;max-width:650px}
h1{color:#48aaff}
input,button{padding:12px;border:0;border-radius:8px;margin:5px}
button{background:#1685ef;color:white}
.key{overflow-wrap:anywhere}
</style>
"""

@app.route("/login", methods=["GET","POST"])
def login():
    msg = ""
    if request.method == "POST":
        import hmac
        if hmac.compare_digest(request.form.get("password",""), ADMIN_PASSWORD):
            session.clear()
            session["admin"] = True
            return redirect("/")
        msg = "Wrong password"
    return render_template_string(STYLE + """
    <div class="card"><h1>DAKU KEY SYSTEM</h1>
    <form method="post">
    <input type="password" name="password" placeholder="Admin Password" required>
    <button>Login</button></form>{{msg}}</div>
    """, msg=msg)

@app.route("/")
@admin_required
def home():
    keys = load_keys()
    return render_template_string(STYLE + """
    <div class="card"><h1>DAKU KEY SYSTEM</h1>
    <h3>Total Keys: {{keys|length}}</h3>
    <h3>Active Keys: {{active}}</h3>
    <form method="post" action="/create">
    <button>Create New License Key</button></form>
    {% for key, enabled in keys.items() %}
    <div class="card"><p class="key">{{key}}</p>
    <p>{{'Active' if enabled else 'Disabled'}}</p>
    <form method="post" action="/toggle">
    <input type="hidden" name="key" value="{{key}}">
    <button>Enable / Disable</button></form>
    <form method="post" action="/delete">
    <input type="hidden" name="key" value="{{key}}">
    <button>Delete Key</button></form></div>
    {% endfor %}<a href="/logout">Logout</a></div>
    """, keys=keys, active=sum(1 for v in keys.values() if v is True))

@app.route("/create", methods=["POST"])
@admin_required
def create():
    keys = load_keys()
    key = "DAKU-" + secrets.token_hex(6).upper()
    keys[key] = True
    save_keys(keys)
    return redirect("/")

@app.route("/toggle", methods=["POST"])
@admin_required
def toggle():
    keys = load_keys()
    key = request.form.get("key","")
    if key in keys and isinstance(keys[key], bool):
        keys[key] = not keys[key]
        save_keys(keys)
    return redirect("/")

@app.route("/delete", methods=["POST"])
@admin_required
def delete():
    keys = load_keys()
    key = request.form.get("key","")
    if key in keys:
        del keys[key]
        save_keys(keys)
    return redirect("/")

@app.route("/logout")
def logout():
    session.clear()
    return redirect("/login")

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5001)
