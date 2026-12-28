from flask import Flask, render_template, request, redirect, url_for, session, flash
from werkzeug.security import generate_password_hash, check_password_hash
import sqlite3
from pathlib import Path
from config import DOMAIN, DESCRIPTION, FUNCTIONS, RECORD_LABEL, SAMPLE_RECORDS

app = Flask(__name__)
app.secret_key = "change-this-secret-key-before-real-use"
DB = Path(__file__).with_name("database.db")

def connect():
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    return con

def init_db():
    with connect() as con:
        con.execute("""CREATE TABLE IF NOT EXISTS users(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL, email TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL, role TEXT NOT NULL DEFAULT 'user')""")
        con.execute("""CREATE TABLE IF NOT EXISTS records(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL, details TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'Новая')""")
        count = con.execute("SELECT COUNT(*) FROM records").fetchone()[0]
        if count == 0:
            con.executemany("INSERT INTO records(title, details, status) VALUES(?,?,?)",
                            [(x[0], x[1], "В работе") for x in SAMPLE_RECORDS])
        admin = con.execute("SELECT id FROM users WHERE email='admin@example.com'").fetchone()
        if not admin:
            con.execute("INSERT INTO users(name,email,password,role) VALUES(?,?,?,?)",
                        ("Администратор", "admin@example.com",
                         generate_password_hash("Admin123!"), "admin"))

@app.context_processor
def common():
    return {"domain": DOMAIN, "description": DESCRIPTION, "functions": FUNCTIONS,
            "record_label": RECORD_LABEL}

@app.route("/")
def index():
    with connect() as con:
        total = con.execute("SELECT COUNT(*) FROM records").fetchone()[0]
        latest = con.execute("SELECT * FROM records ORDER BY id DESC LIMIT 5").fetchall()
    return render_template("index.html", total=total, latest=latest)

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        if not name or not email or len(password) < 6:
            flash("Заполните поля. Пароль должен содержать не менее 6 символов.", "error")
        else:
            try:
                with connect() as con:
                    con.execute("INSERT INTO users(name,email,password) VALUES(?,?,?)",
                                (name, email, generate_password_hash(password)))
                flash("Регистрация успешна. Теперь войдите.", "success")
                return redirect(url_for("login"))
            except sqlite3.IntegrityError:
                flash("Пользователь с таким e-mail уже существует.", "error")
    return render_template("register.html")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        with connect() as con:
            user = con.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
        if user and check_password_hash(user["password"], password):
            session["user_id"] = user["id"]
            session["name"] = user["name"]
            session["role"] = user["role"]
            return redirect(url_for("admin" if user["role"] == "admin" else "index"))
        flash("Неверный e-mail или пароль.", "error")
    return render_template("login.html")

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("index"))

@app.route("/admin", methods=["GET", "POST"])
def admin():
    if session.get("role") != "admin":
        flash("Доступ разрешён только администратору.", "error")
        return redirect(url_for("login"))
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        details = request.form.get("details", "").strip()
        if title and details:
            with connect() as con:
                con.execute("INSERT INTO records(title,details) VALUES(?,?)", (title, details))
            flash("Запись добавлена.", "success")
        else:
            flash("Заполните название и описание.", "error")
        return redirect(url_for("admin"))
    with connect() as con:
        records = con.execute("SELECT * FROM records ORDER BY id DESC").fetchall()
        users = con.execute("SELECT id,name,email,role FROM users ORDER BY id").fetchall()
    return render_template("admin.html", records=records, users=users)

@app.post("/delete/<int:record_id>")
def delete_record(record_id):
    if session.get("role") != "admin":
        flash("Недостаточно прав.", "error")
        return redirect(url_for("login"))
    with connect() as con:
        con.execute("DELETE FROM records WHERE id=?", (record_id,))
    flash("Запись удалена.", "success")
    return redirect(url_for("admin"))

@app.route("/records")
def records():
    with connect() as con:
        items = con.execute("SELECT * FROM records ORDER BY id DESC").fetchall()
    return render_template("records.html", items=items)

if __name__ == "__main__":
    init_db()
    app.run(debug=True)
