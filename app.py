import os, re, sqlite3
from datetime import datetime
from functools import wraps
from flask import (Flask, render_template, request, redirect, url_for,
                   flash, g, Response)

BASE = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE, "applications.db")
ADMIN_USER = os.environ.get("ADMIN_USER", "admin")
ADMIN_PASS = os.environ.get("ADMIN_PASS", "changeme")   # เปลี่ยนก่อนใช้งานจริง!

POSITIONS = ["นักพัฒนาซอฟต์แวร์", "นักออกแบบ UI/UX", "นักวิเคราะห์ข้อมูล",
             "ผู้จัดการโครงการ", "เจ้าหน้าที่ฝ่ายขาย", "เจ้าหน้าที่ธุรการ"]

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "dev-secret-change-me")


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(_):
    db = g.pop("db", None)
    if db:
        db.close()


def init_db():
    with sqlite3.connect(DB_PATH) as db:
        db.execute("""CREATE TABLE IF NOT EXISTS applications (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            full_name TEXT NOT NULL, email TEXT NOT NULL, phone TEXT NOT NULL,
            position TEXT NOT NULL, experience INTEGER NOT NULL,
            expected_salary INTEGER, cover_letter TEXT,
            status TEXT DEFAULT 'ใหม่',
            created_at TEXT NOT NULL)""")


def require_admin(f):
    @wraps(f)
    def wrapper(*a, **kw):
        auth = request.authorization
        if not auth or auth.username != ADMIN_USER or auth.password != ADMIN_PASS:
            return Response("ต้องเข้าสู่ระบบ", 401,
                            {"WWW-Authenticate": 'Basic realm="Admin"'})
        return f(*a, **kw)
    return wrapper


@app.route("/", methods=["GET", "POST"])
def apply():
    form = request.form
    if request.method == "POST":
        errors = []
        name = form.get("full_name", "").strip()
        email = form.get("email", "").strip()
        phone = re.sub(r"[\s-]", "", form.get("phone", ""))
        position = form.get("position", "")
        exp = form.get("experience", "")
        salary = form.get("expected_salary", "").strip()
        letter = form.get("cover_letter", "").strip()

        if len(name) < 2: errors.append("กรุณากรอกชื่อ-นามสกุล")
        if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email): errors.append("อีเมลไม่ถูกต้อง")
        if not re.match(r"^0\d{8,9}$", phone): errors.append("เบอร์โทรไม่ถูกต้อง (เช่น 0812345678)")
        if position not in POSITIONS: errors.append("กรุณาเลือกตำแหน่ง")
        if not exp.isdigit() or not 0 <= int(exp) <= 50: errors.append("ประสบการณ์ไม่ถูกต้อง")
        if salary and not salary.isdigit(): errors.append("เงินเดือนที่คาดหวังต้องเป็นตัวเลข")

        if errors:
            for e in errors: flash(e, "error")
            return render_template("apply.html", positions=POSITIONS, form=form), 400

        get_db().execute(
            """INSERT INTO applications (full_name,email,phone,position,experience,
               expected_salary,cover_letter,created_at)
               VALUES (?,?,?,?,?,?,?,?)""",
            (name, email, phone, position, int(exp), int(salary) if salary else None,
             letter, datetime.now().strftime("%Y-%m-%d %H:%M")))
        get_db().commit()
        return redirect(url_for("success"))
    return render_template("apply.html", positions=POSITIONS, form={})


@app.route("/success")
def success():
    return render_template("success.html")


@app.route("/admin")
@require_admin
def admin():
    q = request.args.get("q", "").strip()
    sql, args = "SELECT * FROM applications", ()
    if q:
        sql += " WHERE full_name LIKE ? OR position LIKE ? OR email LIKE ?"
        args = (f"%{q}%",) * 3
    rows = get_db().execute(sql + " ORDER BY id DESC", args).fetchall()
    return render_template("admin.html", rows=rows, q=q)


@app.route("/admin/status/<int:app_id>", methods=["POST"])
@require_admin
def set_status(app_id):
    status = request.form.get("status")
    if status in ("ใหม่", "นัดสัมภาษณ์", "รับเข้าทำงาน", "ไม่ผ่าน"):
        get_db().execute("UPDATE applications SET status=? WHERE id=?", (status, app_id))
        get_db().commit()
    return redirect(url_for("admin"))





init_db()
if __name__ == "__main__":
    app.run(debug=True)
