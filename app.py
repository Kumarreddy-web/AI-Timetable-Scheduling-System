from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify
import sqlite3, random, os

app = Flask(__name__)
app.secret_key = "timetable_secret_2025"

DB = "timetable.db"

DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"]
PERIODS = ["9:00-10:00", "10:00-11:00", "11:00-12:00", "12:00-1:00(Lunch)", "1:00-2:00", "2:00-3:00", "3:00-4:00"]

def get_db():
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    c = conn.cursor()
    c.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT, email TEXT UNIQUE, password TEXT, role TEXT
        );
        CREATE TABLE IF NOT EXISTS faculty (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT, department TEXT, subjects TEXT, max_hours INTEGER
        );
        CREATE TABLE IF NOT EXISTS subjects (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            code TEXT, name TEXT, department TEXT, hours_per_week INTEGER
        );
        CREATE TABLE IF NOT EXISTS rooms (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            room_no TEXT, capacity INTEGER, room_type TEXT
        );
        CREATE TABLE IF NOT EXISTS timetable (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            department TEXT, batch TEXT, day TEXT,
            period TEXT, subject_id INTEGER, faculty_id INTEGER, room_id INTEGER
        );
    """)
    # Seed admin user
    c.execute("SELECT * FROM users WHERE email='admin@act.edu'")
    if not c.fetchone():
        c.execute("INSERT INTO users(name,email,password,role) VALUES(?,?,?,?)",
                  ("Admin","admin@act.edu","admin123","admin"))
        c.execute("INSERT INTO users(name,email,password,role) VALUES(?,?,?,?)",
                  ("Dr. Ramesh","ramesh@act.edu","faculty123","faculty"))
        c.execute("INSERT INTO users(name,email,password,role) VALUES(?,?,?,?)",
                  ("Student A","student@act.edu","student123","student"))

    # Seed faculty
    c.execute("SELECT COUNT(*) FROM faculty")
    if c.fetchone()[0] == 0:
        faculty_data = [
            ("Dr. Ramesh Kumar",  "CSE", "Python,AI",     16),
            ("Mrs. Priya Sharma", "CSE", "Flask,DBMS",     14),
            ("Mr. Arun Raj",      "CSE", "Algorithms,Math",16),
            ("Dr. Meena Devi",    "CSE", "Networks,OS",    14),
            ("Mr. Karthik S",     "CSE", "Web,Java",       16),
        ]
        c.executemany("INSERT INTO faculty(name,department,subjects,max_hours) VALUES(?,?,?,?)", faculty_data)

    # Seed subjects
    c.execute("SELECT COUNT(*) FROM subjects")
    if c.fetchone()[0] == 0:
        subjects_data = [
            ("CS601","Artificial Intelligence",       "CSE",4),
            ("CS602","Flask Web Development",         "CSE",3),
            ("CS603","Advanced Algorithms",           "CSE",4),
            ("CS604","Database Management Systems",   "CSE",3),
            ("CS605","Computer Networks",             "CSE",3),
            ("CS606","Operating Systems",             "CSE",4),
            ("CS607","Java Programming",              "CSE",3),
            ("CS608","Mathematics for Computing",     "CSE",3),
        ]
        c.executemany("INSERT INTO subjects(code,name,department,hours_per_week) VALUES(?,?,?,?)", subjects_data)

    # Seed rooms
    c.execute("SELECT COUNT(*) FROM rooms")
    if c.fetchone()[0] == 0:
        rooms_data = [
            ("Room 101", 60, "Classroom"),
            ("Room 102", 60, "Classroom"),
            ("Room 103", 40, "Classroom"),
            ("Lab 201",  30, "Lab"),
            ("Hall A",  120, "Seminar Hall"),
        ]
        c.executemany("INSERT INTO rooms(room_no,capacity,room_type) VALUES(?,?,?)", rooms_data)

    conn.commit()
    conn.close()

# ── AUTH ─────────────────────────────────────────────────────────────────────
@app.route("/", methods=["GET","POST"])
def login():
    if request.method == "POST":
        email = request.form["email"]
        pwd   = request.form["password"]
        conn  = get_db()
        user  = conn.execute("SELECT * FROM users WHERE email=? AND password=?", (email,pwd)).fetchone()
        conn.close()
        if user:
            session["user_id"]   = user["id"]
            session["user_name"] = user["name"]
            session["user_role"] = user["role"]
            if user["role"] == "admin":
                return redirect(url_for("dashboard"))
            elif user["role"] == "faculty":
                return redirect(url_for("faculty_view"))
            else:
                return redirect(url_for("student_view"))
        flash("Invalid credentials. Please try again.", "danger")
    return render_template("login.html")

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))

# ── ADMIN DASHBOARD ───────────────────────────────────────────────────────────
@app.route("/dashboard")
def dashboard():
    if session.get("user_role") != "admin":
        return redirect(url_for("login"))
    conn = get_db()
    faculty_count  = conn.execute("SELECT COUNT(*) FROM faculty").fetchone()[0]
    subject_count  = conn.execute("SELECT COUNT(*) FROM subjects").fetchone()[0]
    room_count     = conn.execute("SELECT COUNT(*) FROM rooms").fetchone()[0]
    tt_count       = conn.execute("SELECT COUNT(*) FROM timetable").fetchone()[0]
    conn.close()
    return render_template("dashboard.html",
        faculty_count=faculty_count, subject_count=subject_count,
        room_count=room_count, tt_count=tt_count)

# ── COURSES PAGE ──────────────────────────────────────────────────────────────
@app.route("/courses")
def courses():
    if not session.get("user_role"):
        return redirect(url_for("login"))
    conn = get_db()
    subjects = conn.execute("SELECT * FROM subjects").fetchall()
    conn.close()
    return render_template("courses.html", subjects=subjects)

# ── FACULTY PAGE ──────────────────────────────────────────────────────────────
@app.route("/faculty")
def faculty_page():
    if session.get("user_role") != "admin":
        return redirect(url_for("login"))
    conn = get_db()
    faculty = conn.execute("SELECT * FROM faculty").fetchall()
    conn.close()
    return render_template("faculty.html", faculty=faculty)

# ── ROOMS PAGE ────────────────────────────────────────────────────────────────
@app.route("/rooms")
def rooms_page():
    if session.get("user_role") != "admin":
        return redirect(url_for("login"))
    conn = get_db()
    rooms = conn.execute("SELECT * FROM rooms").fetchall()
    conn.close()
    return render_template("rooms.html", rooms=rooms)

# ── GENERATE TIMETABLE ────────────────────────────────────────────────────────
@app.route("/generate", methods=["GET","POST"])
def generate():
    if session.get("user_role") != "admin":
        return redirect(url_for("login"))
    if request.method == "POST":
        dept  = request.form.get("department","CSE")
        batch = request.form.get("batch","2022-2026")
        conn  = get_db()
        # Clear old timetable for this dept/batch
        conn.execute("DELETE FROM timetable WHERE department=? AND batch=?",(dept,batch))
        subjects = conn.execute("SELECT * FROM subjects WHERE department=?",(dept,)).fetchall()
        faculty  = conn.execute("SELECT * FROM faculty  WHERE department=?",(dept,)).fetchall()
        rooms    = conn.execute("SELECT * FROM rooms").fetchall()

        used = set()
        entries = []
        sub_cycle = list(subjects) * 5  # enough to fill week
        random.shuffle(sub_cycle)
        idx = 0
        for day in DAYS:
            for period in PERIODS:
                if "Lunch" in period:
                    continue
                key = (day, period)
                if key in used:
                    continue
                if idx >= len(sub_cycle):
                    break
                sub = sub_cycle[idx]; idx += 1
                fac = random.choice(faculty)
                room = random.choice(rooms)
                used.add(key)
                entries.append((dept, batch, day, period, sub["id"], fac["id"], room["id"]))

        conn.executemany(
            "INSERT INTO timetable(department,batch,day,period,subject_id,faculty_id,room_id) VALUES(?,?,?,?,?,?,?)",
            entries)
        conn.commit()
        conn.close()
        flash(f"Timetable generated successfully for {dept} - {batch}!", "success")
        return redirect(url_for("view_timetable"))
    return render_template("generate.html")

# ── VIEW TIMETABLE ────────────────────────────────────────────────────────────
@app.route("/timetable")
def view_timetable():
    if not session.get("user_role"):
        return redirect(url_for("login"))
    conn = get_db()
    rows = conn.execute("""
        SELECT t.day, t.period, s.code, s.name, f.name as fname, r.room_no
        FROM timetable t
        JOIN subjects s ON t.subject_id = s.id
        JOIN faculty  f ON t.faculty_id = f.id
        JOIN rooms    r ON t.room_id    = r.id
        WHERE t.department='CSE' AND t.batch='2022-2026'
    """).fetchall()
    conn.close()

    # Build grid: {day: {period: entry}}
    grid = {day: {p: None for p in PERIODS} for day in DAYS}
    for row in rows:
        if row["day"] in grid and row["period"] in grid[row["day"]]:
            grid[row["day"]][row["period"]] = row

    return render_template("timetable.html", grid=grid, days=DAYS, periods=PERIODS)

# ── FACULTY VIEW ──────────────────────────────────────────────────────────────
@app.route("/faculty-view")
def faculty_view():
    if not session.get("user_role"):
        return redirect(url_for("login"))
    conn = get_db()
    # Show schedule for first faculty
    fac = conn.execute("SELECT * FROM faculty LIMIT 1").fetchone()
    rows = []
    if fac:
        rows = conn.execute("""
            SELECT t.day, t.period, s.code, s.name, r.room_no
            FROM timetable t
            JOIN subjects s ON t.subject_id = s.id
            JOIN rooms    r ON t.room_id    = r.id
            WHERE t.faculty_id=?
        """, (fac["id"],)).fetchall()
    conn.close()
    grid = {day: {p: None for p in PERIODS} for day in DAYS}
    for row in rows:
        if row["day"] in grid and row["period"] in grid[row["day"]]:
            grid[row["day"]][row["period"]] = row
    return render_template("faculty_view.html", grid=grid, days=DAYS, periods=PERIODS,
                           faculty_name=fac["name"] if fac else "Faculty")

# ── STUDENT VIEW ──────────────────────────────────────────────────────────────
@app.route("/student-view")
def student_view():
    return redirect(url_for("view_timetable"))

# ── CONTACT ───────────────────────────────────────────────────────────────────
@app.route("/contact", methods=["GET","POST"])
def contact():
    if request.method == "POST":
        flash("Your message has been sent successfully!", "success")
    return render_template("contact.html")

if __name__ == "__main__":
    init_db()
    app.run(debug=True,port=5500)
