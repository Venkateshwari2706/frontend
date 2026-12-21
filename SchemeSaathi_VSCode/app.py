from datetime import datetime
from functools import wraps
from flask import Flask, render_template, request, jsonify, redirect, url_for, session, flash
from werkzeug.security import check_password_hash
from database import init_db, connect

app = Flask(__name__)
app.secret_key = "change-this-secret-before-deployment"
init_db()

def admin_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get("admin_id"):
            return redirect(url_for("login"))
        return fn(*args, **kwargs)
    return wrapper

@app.route("/")
def home():
    return redirect(url_for("dashboard" if session.get("admin_id") else "login"))

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        with connect() as con:
            admin = con.execute("SELECT * FROM admins WHERE username=?", (username,)).fetchone()
        if admin and check_password_hash(admin["password_hash"], password):
            session["admin_id"] = admin["id"]
            session["admin_name"] = admin["username"]
            return redirect(url_for("dashboard"))
        flash("Invalid username or password.", "error")
    return render_template("login.html")

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))

@app.route("/dashboard")
@admin_required
def dashboard():
    return render_template("dashboard.html", admin_name=session.get("admin_name", "Admin"))

@app.route("/citizens")
@admin_required
def citizens_page():
    return render_template("citizens.html")

@app.route("/calls")
@admin_required
def calls_page():
    return render_template("calls.html")

@app.route("/schemes")
@admin_required
def schemes_page():
    return render_template("schemes.html")

@app.route("/summaries")
@admin_required
def summaries_page():
    return render_template("summaries.html")

@app.route("/sms")
@admin_required
def sms_page():
    return render_template("sms.html")

@app.route("/api/stats")
@admin_required
def api_stats():
    with connect() as con:
        total_citizens = con.execute("SELECT COUNT(*) FROM citizens").fetchone()[0]
        total_calls = con.execute("SELECT COUNT(*) FROM calls").fetchone()[0]
        completed = con.execute("SELECT COUNT(*) FROM calls WHERE status='Completed'").fetchone()[0]
        pending = con.execute("SELECT COUNT(*) FROM calls WHERE status IN ('Pending','In progress')").fetchone()[0]
        failed = con.execute("SELECT COUNT(*) FROM calls WHERE status IN ('Failed','Missed')").fetchone()[0]
        delivered = con.execute("SELECT COUNT(*) FROM sms_logs WHERE status='Delivered'").fetchone()[0]
        sms_total = con.execute("SELECT COUNT(*) FROM sms_logs").fetchone()[0]
        duration = con.execute("SELECT COALESCE(SUM(duration_seconds),0) FROM calls WHERE status='Completed'").fetchone()[0]
    return jsonify(dict(total_citizens=total_citizens, total_calls=total_calls,
        completed_calls=completed, pending_calls=pending, failed_calls=failed,
        sms_delivered=delivered, sms_total=sms_total, total_duration=duration))

@app.route("/api/citizens", methods=["GET", "POST"])
@admin_required
def api_citizens():
    if request.method == "POST":
        data = request.get_json(silent=True) or {}
        name, phone = data.get("name", "").strip(), data.get("phone", "").strip()
        try: age = int(data.get("age", 0))
        except (TypeError, ValueError): age = 0
        if not name or not phone or not 1 <= age <= 120:
            return jsonify(error="Enter a name, phone number and valid age."), 400
        if data.get("consent") is not True:
            return jsonify(error="Explicit consent is required before calls."), 400
        with connect() as con:
            cur = con.execute("""INSERT INTO citizens(name,phone,age,village,occupation,language,consent)
                VALUES(?,?,?,?,?,?,1)""", (name, phone, age, data.get("village",""),
                data.get("occupation",""), data.get("language","Tamil")))
            citizen_id = cur.lastrowid
            code = f"SS-CIT-{citizen_id:04d}"
            con.execute("UPDATE citizens SET citizen_code=? WHERE id=?", (code, citizen_id))
        return jsonify(message="Citizen registered.", citizen_code=code)
    with connect() as con:
        rows = con.execute("SELECT * FROM citizens ORDER BY id DESC").fetchall()
    return jsonify([dict(r) for r in rows])

@app.route("/api/calls", methods=["GET", "POST"])
@admin_required
def api_calls():
    if request.method == "POST":
        data = request.get_json(silent=True) or {}
        try: citizen_id = int(data.get("citizen_id", 0))
        except (TypeError, ValueError): citizen_id = 0
        now = datetime.now().isoformat(timespec="seconds")
        with connect() as con:
            citizen = con.execute("SELECT * FROM citizens WHERE id=?", (citizen_id,)).fetchone()
            if not citizen: return jsonify(error="Citizen not found."), 404
            if not citizen["consent"]: return jsonify(error="Citizen has not consented to calls."), 400
            cur = con.execute("INSERT INTO calls(citizen_id,status,started_at,language) VALUES(?,?,?,?)",
                              (citizen_id, "Pending", now, citizen["language"]))
            call_id = cur.lastrowid
            code = f"SS-CALL-{call_id:04d}"
            con.execute("UPDATE calls SET call_code=? WHERE id=?", (code, call_id))
        return jsonify(message="Demo call record created. No real call was placed.", call_code=code)
    with connect() as con:
        rows = con.execute("""SELECT calls.*, citizens.citizen_code, citizens.name, citizens.phone
            FROM calls JOIN citizens ON citizens.id=calls.citizen_id ORDER BY calls.id DESC""").fetchall()
    return jsonify([dict(r) for r in rows])

@app.route("/api/schemes")
@admin_required
def api_schemes():
    with connect() as con:
        rows = con.execute("SELECT * FROM schemes ORDER BY name").fetchall()
    return jsonify([dict(r) for r in rows])

@app.route("/api/summaries")
@admin_required
def api_summaries():
    with connect() as con:
        rows = con.execute("""SELECT summaries.*, calls.call_code, citizens.citizen_code, citizens.name
            FROM summaries JOIN calls ON calls.id=summaries.call_id
            JOIN citizens ON citizens.id=calls.citizen_id ORDER BY summaries.id DESC""").fetchall()
    return jsonify([dict(r) for r in rows])

@app.route("/api/sms")
@admin_required
def api_sms():
    with connect() as con:
        rows = con.execute("""SELECT sms_logs.*, citizens.citizen_code, citizens.name, calls.call_code
            FROM sms_logs JOIN citizens ON citizens.id=sms_logs.citizen_id
            LEFT JOIN calls ON calls.id=sms_logs.call_id ORDER BY sms_logs.id DESC""").fetchall()
    return jsonify([dict(r) for r in rows])

@app.route("/api/demo-complete-call/<int:call_id>", methods=["POST"])
@admin_required
def demo_complete_call(call_id):
    """Demo-only simulation; does not contact a citizen or send an SMS."""
    with connect() as con:
        call = con.execute("SELECT * FROM calls WHERE id=?", (call_id,)).fetchone()
        if not call: return jsonify(error="Call not found."), 404
        end = datetime.now()
        start = datetime.fromisoformat(call["started_at"])
        seconds = max(0, int((end - start).total_seconds()))
        con.execute("UPDATE calls SET status='Completed', ended_at=?, duration_seconds=? WHERE id=?",
                    (end.isoformat(timespec="seconds"), seconds, call_id))
        scheme = con.execute("SELECT * FROM schemes ORDER BY id LIMIT 1").fetchone()
        if scheme:
            con.execute("INSERT OR IGNORE INTO call_schemes(call_id,scheme_id) VALUES(?,?)", (call_id, scheme["id"]))
        con.execute("""INSERT OR REPLACE INTO summaries(call_id,summary,interest,follow_up)
            VALUES(?,?,?,?)""", (call_id,
            "Demo summary: citizen discussed possible welfare assistance. Verify all details before advising.",
            "Welfare assistance", "Visit the relevant authorised office after checking official eligibility."))
        citizen = con.execute("SELECT * FROM citizens WHERE id=?", (call["citizen_id"],)).fetchone()
        msg = f"Scheme Saathi: Thank you {citizen['name']}. Please verify scheme eligibility and documents with the official department. This is a demo message."
        sms_cur = con.execute("""INSERT INTO sms_logs(citizen_id,call_id,message,status)
            VALUES(?,?,?,'Not sent (demo)')""", (citizen["id"], call_id, msg))
        sms_id = sms_cur.lastrowid
        con.execute("UPDATE sms_logs SET sms_code=? WHERE id=?", (f"SS-SMS-{sms_id:04d}", sms_id))
    return jsonify(message="Demo call completed; summary and unsent demo SMS record created.")

if __name__ == "__main__":
    app.run(debug=True)

from flask import jsonify, request
import sqlite3

@app.route('/delete-citizen/<int:citizen_id>', methods=['DELETE'])
def delete_citizen(citizen_id):

    conn = sqlite3.connect('schemes.db')
    cursor = conn.cursor()

    cursor.execute(
        "DELETE FROM citizens WHERE id = ?",
        (citizen_id,)
    )

    if cursor.rowcount == 0:
        conn.close()
        return jsonify({"message": "Citizen not found"}), 404

    conn.commit()
    conn.close()

    return jsonify({
        "message": "Citizen deleted successfully"
    })
