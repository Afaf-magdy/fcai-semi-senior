"""
FCAI Semi Seniors 26' - Flask Backend
Run locally: python app.py
Deploy:      gunicorn app:app
"""

import os, json, sqlite3
from datetime import datetime
from functools import wraps
from flask import (Flask, render_template, request, redirect,
                   url_for, session, jsonify, flash, send_from_directory)
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "fcai-dev-secret-change-me")

BASE_DIR    = os.path.dirname(os.path.abspath(__file__))
DB_PATH     = os.path.join(BASE_DIR, "database", "fcai.db")
UPLOAD_DIR  = os.path.join(BASE_DIR, "static", "uploads")
ALLOWED_EXT = {"png", "jpg", "jpeg", "gif", "webp"}

os.makedirs(UPLOAD_DIR, exist_ok=True)
os.makedirs(os.path.join(BASE_DIR, "database"), exist_ok=True)

DEPARTMENTS = {
    "CS": {"name": "Cyber Security",        "color": "#6C63FF", "icon": "💻"},
    "AI": {"name": "Artificial Intelligence", "color": "#FF6584", "icon": "🤖"},
    "MP": {"name": "Mobile Programming",     "color": "#43B89C", "icon": "📊"},
    "MI": {"name": "Medical Informatics",            "color": "#F9A825", "icon": "📈"},
}

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    schema = os.path.join(BASE_DIR, "database", "schema.sql")
    with get_db() as conn:
        with open(schema) as f:
            conn.executescript(f.read())

def allowed_file(fn):
    return "." in fn and fn.rsplit(".", 1)[1].lower() in ALLOWED_EXT

def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if "user_id" not in session:
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return decorated

app.jinja_env.globals["enumerate"] = enumerate

QUIZ_QUESTIONS = [
    {"id":1,"question":"What excites you the most?","options":[
        {"text":"Building algorithms and solving complex problems","scores":{"CS":3,"AI":2}},
        {"text":"Making machines think and learn like humans","scores":{"AI":3,"DS":1}},
        {"text":"Managing data and supporting business decisions","scores":{"IS":3,"DS":2}},
        {"text":"Discovering patterns hidden in massive datasets","scores":{"DS":3,"AI":1}},
    ]},
    {"id":2,"question":"Your dream project would be:","options":[
        {"text":"Writing an OS kernel or compiler","scores":{"CS":3}},
        {"text":"Training a model that beats humans at chess","scores":{"AI":3,"DS":1}},
        {"text":"A system that streamlines hospital records","scores":{"IS":3}},
        {"text":"A dashboard predicting stock markets","scores":{"DS":3,"IS":1}},
    ]},
    {"id":3,"question":"Which course sounds most fun?","options":[
        {"text":"Algorithms & Data Structures","scores":{"CS":3,"AI":1}},
        {"text":"Deep Learning & Neural Networks","scores":{"AI":3,"DS":1}},
        {"text":"Database Management Systems","scores":{"IS":3,"DS":1}},
        {"text":"Statistical Learning & Analytics","scores":{"DS":3,"IS":1}},
    ]},
    {"id":4,"question":"How do you prefer to work?","options":[
        {"text":"Alone, deep in low-level code","scores":{"CS":3}},
        {"text":"Experimenting with models and research","scores":{"AI":3,"DS":1}},
        {"text":"Collaborating with teams & stakeholders","scores":{"IS":3}},
        {"text":"Crunching numbers and visualizing results","scores":{"DS":3,"IS":1}},
    ]},
    {"id":5,"question":"Which word resonates most with you?","options":[
        {"text":"Performance","scores":{"CS":3}},
        {"text":"Intelligence","scores":{"AI":3}},
        {"text":"Integration","scores":{"IS":3}},
        {"text":"Insight","scores":{"DS":3}},
    ]},
]

def calculate_department(answers):
    scores = {"CS":0,"AI":0,"IS":0,"DS":0}
    for q_id, opt_idx in answers.items():
        q = next((q for q in QUIZ_QUESTIONS if str(q["id"])==str(q_id)), None)
        if q and 0 <= opt_idx < len(q["options"]):
            for dept, pts in q["options"][opt_idx]["scores"].items():
                scores[dept] += pts
    return max(scores, key=scores.get), scores

@app.route("/")
def welcome():
    return render_template("welcome.html")

@app.route("/gallery")
def gallery():
    db = get_db()
    profiles = db.execute("""
        SELECT p.full_name,p.photo_filename,p.senior_quote,p.department,u.username
        FROM profiles p JOIN users u ON p.user_id=u.id
        WHERE p.photo_filename IS NOT NULL ORDER BY p.created_at ASC
    """).fetchall()
    return render_template("gallery.html", profiles=profiles, departments=DEPARTMENTS,
                           current_user=session.get("username"))

@app.route("/register", methods=["GET","POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username","").strip()
        email    = request.form.get("email","").strip()
        password = request.form.get("password","")
        if not username or not email or not password:
            flash("All fields are required.", "error")
            return render_template("auth.html", mode="register")
        db = get_db()
        if db.execute("SELECT id FROM users WHERE username=? OR email=?",(username,email)).fetchone():
            flash("Username or email already taken.", "error")
            return render_template("auth.html", mode="register")
        cur = db.execute("INSERT INTO users (username,email,password_hash) VALUES (?,?,?)",
                         (username, email, generate_password_hash(password)))
        db.commit()
        session["user_id"]  = cur.lastrowid
        session["username"] = username
        flash("Account created! Set up your profile.", "success")
        return redirect(url_for("profile_setup"))
    return render_template("auth.html", mode="register")

@app.route("/login", methods=["GET","POST"])
def login():
    if request.method == "POST":
        identifier = request.form.get("identifier","").strip()
        password   = request.form.get("password","")
        db   = get_db()
        user = db.execute("SELECT * FROM users WHERE username=? OR email=?",
                          (identifier,identifier)).fetchone()
        if user and check_password_hash(user["password_hash"], password):
            session["user_id"]  = user["id"]
            session["username"] = user["username"]
            flash("Welcome back!", "success")
            return redirect(url_for("gallery"))
        flash("Invalid credentials.", "error")
    return render_template("auth.html", mode="login")

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("welcome"))

@app.route("/profile/setup", methods=["GET","POST"])
@login_required
def profile_setup():
    db = get_db()
    if request.method == "POST":
        full_name    = request.form.get("full_name","").strip()
        senior_quote = request.form.get("senior_quote","").strip()
        chosen_dept  = request.form.get("department","").strip() or None
        photo_file   = request.files.get("photo")
        photo_filename = None
        if photo_file and allowed_file(photo_file.filename):
            fname = secure_filename(f"user_{session['user_id']}_{photo_file.filename}")
            photo_file.save(os.path.join(UPLOAD_DIR, fname))
            photo_filename = fname
        existing = db.execute("SELECT id,photo_filename FROM profiles WHERE user_id=?",
                              (session["user_id"],)).fetchone()
        if existing:
            if not photo_filename:
                photo_filename = existing["photo_filename"]
            if chosen_dept:
                db.execute("""UPDATE profiles SET full_name=?,photo_filename=?,senior_quote=?,
                              department=?,quiz_completed=1,updated_at=? WHERE user_id=?""",
                           (full_name,photo_filename,senior_quote,chosen_dept,datetime.utcnow(),session["user_id"]))
            else:
                db.execute("""UPDATE profiles SET full_name=?,photo_filename=?,senior_quote=?,
                              updated_at=? WHERE user_id=?""",
                           (full_name,photo_filename,senior_quote,datetime.utcnow(),session["user_id"]))
        else:
            db.execute("INSERT INTO profiles (user_id,full_name,photo_filename,senior_quote,department) VALUES (?,?,?,?,?)",
                       (session["user_id"],full_name,photo_filename,senior_quote,chosen_dept))
        db.commit()
        flash("Profile saved!", "success")
        prof = db.execute("SELECT quiz_completed,department FROM profiles WHERE user_id=?",(session["user_id"],)).fetchone()
        if not prof or (not prof["quiz_completed"] and not prof["department"]):
            return redirect(url_for("quiz"))
        return redirect(url_for("gallery"))
    profile = db.execute("SELECT * FROM profiles WHERE user_id=?",(session["user_id"],)).fetchone()
    return render_template("profile_setup.html", profile=profile)

@app.route("/quiz", methods=["GET","POST"])
@login_required
def quiz():
    if request.method == "POST":
        answers_raw = request.json or {}
        answers = {str(k):int(v) for k,v in answers_raw.items()}
        dept, scores = calculate_department(answers)
        db = get_db()
        db.execute("""INSERT OR REPLACE INTO quiz_results
                      (user_id,cs_score,ai_score,is_score,ds_score,answers,suggested_dept)
                      VALUES (?,?,?,?,?,?,?)""",
                   (session["user_id"],scores["CS"],scores["AI"],
                    scores["IS"],scores["DS"],json.dumps(answers),dept))
        db.execute("UPDATE profiles SET department=?,quiz_completed=1,updated_at=? WHERE user_id=?",
                   (dept,datetime.utcnow(),session["user_id"]))
        db.commit()
        return jsonify({"department":dept,"info":DEPARTMENTS[dept],"scores":scores})
    return render_template("quiz.html", questions=QUIZ_QUESTIONS)

@app.route("/uploads/<filename>")
def uploaded_file(filename):
    return send_from_directory(UPLOAD_DIR, filename)

@app.route("/api/gallery")
def api_gallery():
    db   = get_db()
    rows = db.execute("""SELECT p.full_name,p.photo_filename,p.senior_quote,p.department,u.username
        FROM profiles p JOIN users u ON p.user_id=u.id
        WHERE p.photo_filename IS NOT NULL ORDER BY p.created_at ASC""").fetchall()
    return jsonify([dict(r) for r in rows])

init_db()

if __name__ == "__main__":
    app.run()