"""Personal Process Navigator: guided paperwork assistant (Flask + SQLite + optional Gemini)."""
import json
import os
import re
import secrets
import time
import uuid
from datetime import datetime
from functools import wraps

from flask import (Flask, abort, current_app, flash, g, jsonify, redirect, render_template, request,
                   send_from_directory, session, url_for)
from werkzeug.security import check_password_hash, generate_password_hash

import ai
import db as database
from config import Config
from db import execute, loads_list, query, save_process

CATEGORY_ICONS = {"Education": "🎓", "Finance": "💰", "Business": "🏢", "Government": "🏛️", "Legal": "⚖️"}
MAGIC = {"pdf": b"%PDF", "png": b"\x89PNG", "jpg": b"\xff\xd8\xff", "jpeg": b"\xff\xd8\xff"}
MIME = {"pdf": "application/pdf", "png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg"}
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
PHONE_RE = re.compile(r"^[0-9+\-\s]{8,15}$")

_failed_logins = {}   # key -> [timestamps]   (in-memory; fine for a single-process demo)
_last_ai_call = {}    # user_id -> timestamp


def create_app(config=None):
    app = Flask(__name__)
    app.config.from_object(Config)
    if config:
        app.config.update(config)
    if app.config["SECRET_KEY"] == "dev-only-change-me" and not app.debug and not app.testing:
        app.logger.warning("SECRET_KEY is not set. Put a long random value in .env before deploying.")
    os.makedirs(app.config["UPLOAD_DIR"], exist_ok=True)
    app.teardown_appcontext(database.close_db)

    with app.app_context():
        database.init_db()
        if not query("SELECT 1 FROM processes LIMIT 1"):
            from seed_data import PROCESSES
            for p in PROCESSES:
                save_process(p, source="curated")

    register_hooks(app)
    register_routes(app)
    return app


# ============================================================== helpers ====
def login_required(view):
    @wraps(view)
    def wrapped(*a, **kw):
        if not g.user:
            flash("Please log in to continue.", "warning")
            return redirect(url_for("login", next=request.full_path.rstrip("?")))
        return view(*a, **kw)
    return wrapped


def safe_next(target):
    return target if target and target.startswith("/") and not target.startswith("//") else None


def refresh_progress(user_process_id):
    rows = query("SELECT status FROM process_tracking WHERE user_process_id = ?", (user_process_id,))
    total = len(rows)
    done = sum(1 for r in rows if r["status"] == "Completed")
    progress = round(done * 100 / total) if total else 0
    status = "Completed" if total and done == total else "In Progress"
    execute(
        """UPDATE user_processes SET progress = ?, status = ?,
           completed_at = CASE WHEN ? = 'Completed' THEN COALESCE(completed_at, CURRENT_TIMESTAMP) ELSE NULL END
           WHERE id = ?""",
        (progress, status, status, user_process_id),
    )


def get_user_process(user_id, process_id):
    return query("SELECT * FROM user_processes WHERE user_id = ? AND process_id = ?",
                 (user_id, process_id), one=True)


def start_process(user_id, process_id):
    existing = get_user_process(user_id, process_id)
    if existing:
        return existing["id"]
    up_id = execute("INSERT INTO user_processes (user_id, process_id) VALUES (?, ?)", (user_id, process_id))
    for s in query("SELECT * FROM process_steps WHERE process_id = ? ORDER BY step_number", (process_id,)):
        execute("INSERT INTO process_tracking (user_process_id, step_number, step_name) VALUES (?,?,?)",
                (up_id, s["step_number"], s["step_name"]))
    return up_id


def vault_status(user_id):
    """{document_type: {doc, check}} with the latest check for each vault document."""
    out = {}
    for d in query("SELECT * FROM vault_documents WHERE user_id = ?", (user_id,)):
        check = query("SELECT * FROM document_checks WHERE document_id = ? ORDER BY id DESC LIMIT 1",
                      (d["id"],), one=True)
        out[d["document_type"]] = {"doc": d, "check": check}
    return out


def user_folder(user_id):
    path = os.path.join(current_app.config["UPLOAD_DIR"], str(user_id))
    os.makedirs(path, exist_ok=True)
    return path


def save_check(document_id, result):
    execute(
        """INSERT INTO document_checks (document_id, status, method, extracted_name, summary, issues, guidance)
           VALUES (?,?,?,?,?,?,?)""",
        (document_id, result["status"], result["method"], result.get("extracted_name"), result["summary"],
         json.dumps(result["issues"]), json.dumps(result["guidance"])),
    )


def throttle_ai(user_id):
    """Return seconds to wait (0 if the AI call may proceed)."""
    cooldown = current_app.config["AI_COOLDOWN_SECONDS"]
    remaining = cooldown - (time.time() - _last_ai_call.get(user_id, 0))
    if remaining > 0:
        return round(remaining, 1)
    _last_ai_call[user_id] = time.time()
    return 0


# ================================================================= hooks ====
def register_hooks(app):
    @app.before_request
    def load_user_and_check_csrf():
        g.user = None
        if session.get("user_id"):
            g.user = query("SELECT id, name, email, phone, created_at FROM users WHERE id = ?",
                           (session["user_id"],), one=True)
            if not g.user:
                session.clear()
        if request.method in ("POST", "PUT", "PATCH", "DELETE") and not app.config.get("TESTING_NO_CSRF"):
            sent = request.form.get("csrf_token") or request.headers.get("X-CSRF-Token")
            if not sent or not secrets.compare_digest(sent, session.get("csrf_token", "")):
                abort(400, "Your session expired. Please go back, refresh the page and try again.")

    @app.context_processor
    def inject():
        if "csrf_token" not in session:
            session["csrf_token"] = secrets.token_hex(16)
        return {
            "csrf_token": session["csrf_token"],
            "ai_enabled": ai.ai_enabled(),
            "icon": lambda cat: CATEGORY_ICONS.get(cat, "📄"),
            "loads": loads_list,
        }

    @app.template_filter("pretty_date")
    def pretty_date(value):
        try:
            return datetime.fromisoformat(str(value)).strftime("%d %b %Y")
        except (TypeError, ValueError):
            return value or ""

    @app.after_request
    def security_headers(resp):
        resp.headers.setdefault("X-Content-Type-Options", "nosniff")
        resp.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        resp.headers.setdefault("Referrer-Policy", "same-origin")
        return resp

    for code, title, msg in [
        (400, "Request problem", "Something about that request was not valid."),
        (403, "Not allowed", "You do not have access to this page."),
        (404, "Page not found", "We could not find what you were looking for."),
        (413, "File too large", "Files must be 10 MB or smaller."),
        (500, "Something went wrong", "An unexpected error happened. Please try again."),
    ]:
        def handler(e, code=code, title=title, msg=msg):
            detail = getattr(e, "description", None) if code == 400 else msg
            if request.path.startswith("/api/"):
                return jsonify(ok=False, error=detail or msg), code
            return render_template("error.html", code=code, title=title, message=detail or msg), code
        app.register_error_handler(code, handler)


# ================================================================ routes ====
def register_routes(app):

    # ---------------------------------------------------------------- home --
    @app.route("/")
    def index():
        processes = query("SELECT * FROM processes ORDER BY source = 'curated' DESC, id LIMIT 8")
        total = query("SELECT COUNT(*) AS n FROM processes", one=True)["n"]
        return render_template("index.html", processes=processes, total=total)

    # ---------------------------------------------------------------- auth --
    @app.route("/register", methods=["GET", "POST"])
    def register():
        if g.user:
            return redirect(url_for("dashboard"))
        if request.method == "POST":
            f = request.form
            name, email = f.get("name", "").strip(), f.get("email", "").strip().lower()
            phone, pw, pw2 = f.get("phone", "").strip(), f.get("password", ""), f.get("confirm_password", "")
            error = None
            if len(name) < 2:
                error = "Please enter your full name."
            elif not EMAIL_RE.match(email):
                error = "Enter a valid email address."
            elif phone and not PHONE_RE.match(phone):
                error = "Enter a valid phone number."
            elif len(pw) < 8:
                error = "Password must be at least 8 characters."
            elif pw != pw2:
                error = "Passwords do not match."
            elif query("SELECT 1 FROM users WHERE email = ?", (email,), one=True):
                error = "An account with this email already exists."
            if error:
                return render_template("register.html", error=error, form=f), 400
            execute("INSERT INTO users (name, email, phone, password_hash) VALUES (?,?,?,?)",
                    (name, email, phone, generate_password_hash(pw)))
            flash("Account created. Please log in.", "success")
            return redirect(url_for("login"))
        return render_template("register.html", form={})

    @app.route("/login", methods=["GET", "POST"])
    def login():
        if g.user:
            return redirect(url_for("dashboard"))
        nxt = safe_next(request.values.get("next"))
        if request.method == "POST":
            email = request.form.get("email", "").strip().lower()
            key = f"{request.remote_addr}|{email}"
            recent = [t for t in _failed_logins.get(key, []) if time.time() - t < 300]
            if len(recent) >= 5:
                return render_template("login.html", error="Too many attempts. Try again in a few minutes.",
                                       next=nxt), 429
            user = query("SELECT * FROM users WHERE email = ?", (email,), one=True)
            if user and check_password_hash(user["password_hash"], request.form.get("password", "")):
                _failed_logins.pop(key, None)
                csrf = session.get("csrf_token")
                session.clear()
                session["csrf_token"] = csrf or secrets.token_hex(16)
                session["user_id"] = user["id"]
                session.permanent = bool(request.form.get("remember"))
                return redirect(nxt or url_for("dashboard"))
            recent.append(time.time())
            _failed_logins[key] = recent
            return render_template("login.html", error="Incorrect email or password.", next=nxt), 401
        return render_template("login.html", next=nxt)

    @app.route("/logout", methods=["POST"])
    def logout():
        session.clear()
        flash("You have been logged out.", "success")
        return redirect(url_for("login"))

    # ----------------------------------------------------------- processes --
    @app.route("/processes")
    def processes():
        q = request.args.get("q", "").strip()[:80]
        cat = request.args.get("category", "").strip()
        sql, args = "SELECT p.*, (SELECT COUNT(*) FROM process_steps WHERE process_id = p.id) AS step_count, " \
                    "(SELECT COUNT(*) FROM process_requirements WHERE process_id = p.id) AS doc_count " \
                    "FROM processes p WHERE 1=1", []
        if q:
            sql += " AND (LOWER(p.name) LIKE ? OR LOWER(p.description) LIKE ?)"
            args += [f"%{q.lower()}%"] * 2
        if cat:
            sql += " AND p.category = ?"
            args.append(cat)
        sql += " ORDER BY p.source = 'curated' DESC, p.name"
        rows = query(sql, args)
        cats = [r["category"] for r in query("SELECT DISTINCT category FROM processes ORDER BY category")]
        return render_template("processes.html", processes=rows, q=q, category=cat, categories=cats)

    @app.route("/processes/generate", methods=["POST"])
    @login_required
    def generate_process():
        name = request.form.get("process_name", "").strip()
        if not 3 <= len(name) <= 80:
            flash("Enter a process name between 3 and 80 characters.", "warning")
            return redirect(url_for("processes"))
        existing = query("SELECT id FROM processes WHERE LOWER(name) = ?", (name.lower(),), one=True)
        if existing:
            return redirect(url_for("process_detail", process_id=existing["id"]))
        if not ai.ai_enabled():
            flash("AI generation is not configured. Browse the curated processes instead.", "warning")
            return redirect(url_for("processes"))
        wait = throttle_ai(g.user["id"])
        if wait:
            flash(f"Please wait {wait} seconds before generating another process.", "warning")
            return redirect(url_for("processes", q=name))
        data = ai.generate_process(name)
        if not data:
            flash("We could not generate a reliable guide for that. Try a clearer name, e.g. 'Birth Certificate'.",
                  "warning")
            return redirect(url_for("processes", q=name))
        dup = query("SELECT id FROM processes WHERE LOWER(name) = ?", (data["name"].lower(),), one=True)
        pid = dup["id"] if dup else save_process(data, source="ai", created_by=g.user["id"])
        flash("AI-generated guide created. Please double-check details on the official website.", "success")
        return redirect(url_for("process_detail", process_id=pid))

    @app.route("/process/<int:process_id>")
    def process_detail(process_id):
        process = query("SELECT * FROM processes WHERE id = ?", (process_id,), one=True)
        if not process:
            abort(404)
        steps = query("SELECT * FROM process_steps WHERE process_id = ? ORDER BY step_number", (process_id,))
        reqs = query("SELECT * FROM process_requirements WHERE process_id = ? ORDER BY is_required DESC, id",
                     (process_id,))
        up, tracking, vault = None, {}, {}
        if g.user:
            up = get_user_process(g.user["id"], process_id)
            vault = vault_status(g.user["id"])
            if up:
                tracking = {t["step_number"]: t for t in query(
                    "SELECT * FROM process_tracking WHERE user_process_id = ?", (up["id"],))}
        uploaded = sum(1 for r in reqs if r["document_name"] in vault)
        required = [r for r in reqs if r["is_required"]]
        missing_required = sum(1 for r in required if r["document_name"] not in vault)
        current = next((s["step_number"] for s in steps
                        if up and tracking.get(s["step_number"]) and tracking[s["step_number"]]["status"] != "Completed"),
                       None)
        return render_template("process_detail.html", process=process, steps=steps, reqs=reqs, up=up,
                               tracking=tracking, vault=vault, uploaded=uploaded, current_step=current,
                               missing_required=missing_required, required_count=len(required))

    @app.route("/process/<int:process_id>/start", methods=["POST"])
    @login_required
    def process_start(process_id):
        if not query("SELECT 1 FROM processes WHERE id = ?", (process_id,), one=True):
            abort(404)
        start_process(g.user["id"], process_id)
        flash("Process started. Tick off each step as you finish it.", "success")
        return redirect(url_for("process_detail", process_id=process_id))

    @app.route("/tracking/<int:up_id>/step/<int:step>/toggle", methods=["POST"])
    @login_required
    def toggle_step(up_id, step):
        up = query("SELECT * FROM user_processes WHERE id = ? AND user_id = ?", (up_id, g.user["id"]), one=True)
        if not up:
            abort(404)
        row = query("SELECT * FROM process_tracking WHERE user_process_id = ? AND step_number = ?",
                    (up_id, step), one=True)
        if not row:
            abort(404)
        new = "Pending" if row["status"] == "Completed" else "Completed"
        execute("UPDATE process_tracking SET status = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
                (new, row["id"]))
        refresh_progress(up_id)
        return redirect(url_for("process_detail", process_id=up["process_id"]) + f"#step-{step}")

    @app.route("/process/<int:process_id>/remove", methods=["POST"])
    @login_required
    def process_remove(process_id):
        execute("DELETE FROM user_processes WHERE user_id = ? AND process_id = ?", (g.user["id"], process_id))
        flash("Process removed from your dashboard.", "success")
        return redirect(url_for("dashboard"))

    @app.route("/api/process/<int:process_id>/ask", methods=["POST"])
    @login_required
    def ask(process_id):
        process = query("SELECT * FROM processes WHERE id = ?", (process_id,), one=True)
        if not process:
            abort(404)
        question = (request.get_json(silent=True) or {}).get("question", "").strip()
        if not 3 <= len(question) <= 600:
            return jsonify(ok=False, error="Ask a question between 3 and 600 characters."), 400
        wait = throttle_ai(g.user["id"])
        if wait:
            return jsonify(ok=False, error=f"Please wait {wait}s before asking again."), 429
        steps = query("SELECT * FROM process_steps WHERE process_id = ? ORDER BY step_number", (process_id,))
        reqs = query("SELECT * FROM process_requirements WHERE process_id = ?", (process_id,))
        return jsonify(ok=True, answer=ai.answer_question(process, steps, reqs, question))

    # ----------------------------------------------------------- dashboard --
    @app.route("/dashboard")
    @login_required
    def dashboard():
        uid = g.user["id"]
        mine = query(
            """SELECT up.*, p.name AS process_name, p.category,
                      (SELECT COUNT(*) FROM process_tracking WHERE user_process_id = up.id) AS total_steps,
                      (SELECT COUNT(*) FROM process_tracking WHERE user_process_id = up.id AND status='Completed') AS done_steps
               FROM user_processes up JOIN processes p ON p.id = up.process_id
               WHERE up.user_id = ? ORDER BY up.started_at DESC""", (uid,))
        active = [m for m in mine if m["status"] != "Completed"]
        completed = [m for m in mine if m["status"] == "Completed"]
        vault = vault_status(uid)
        attention = sum(1 for v in vault.values() if v["check"] and v["check"]["status"] in ("Needs Attention", "Unreadable"))
        next_action = None
        if active:
            top = active[0]
            step = query("""SELECT * FROM process_tracking WHERE user_process_id = ? AND status != 'Completed'
                            ORDER BY step_number LIMIT 1""", (top["id"],), one=True)
            if step:
                next_action = {"process": top, "step": step}
        hour = datetime.now().hour
        greeting = "Good morning" if hour < 12 else "Good afternoon" if hour < 18 else "Good evening"
        return render_template("dashboard.html", active=active, completed=completed, vault_count=len(vault),
                               attention=attention, next_action=next_action, greeting=greeting)

    # --------------------------------------------------------------- vault --
    @app.route("/vault")
    @login_required
    def vault():
        v = vault_status(g.user["id"])
        items = sorted(v.values(), key=lambda x: x["doc"]["document_type"])
        known = [r["document_name"] for r in query("SELECT DISTINCT document_name FROM process_requirements ORDER BY 1")]
        return render_template("vault.html", items=items, known_types=known)

    @app.route("/vault/upload", methods=["POST"])
    @login_required
    def vault_upload():
        wants_json = request.headers.get("X-Requested-With") == "fetch"
        nxt = safe_next(request.form.get("next")) or url_for("vault")

        def fail(msg, code=400):
            if wants_json:
                return jsonify(ok=False, error=msg), code
            flash(msg, "danger")
            return redirect(nxt)

        doc_type = request.form.get("document_type", "").strip()
        file = request.files.get("document_file")
        if not doc_type or len(doc_type) > 120 or not query(
                "SELECT 1 FROM process_requirements WHERE document_name = ? LIMIT 1", (doc_type,), one=True):
            return fail("Choose a valid document type.")
        if not file or not file.filename:
            return fail("Please choose a file to upload.")
        ext = file.filename.rsplit(".", 1)[-1].lower() if "." in file.filename else ""
        if ext not in app.config["ALLOWED_EXTENSIONS"]:
            return fail("Only PDF, JPG and PNG files are allowed.")
        data = file.read()
        if not data:
            return fail("The file is empty.")
        if not data.startswith(MAGIC[ext]):
            return fail("The file content does not match its extension.")

        folder = user_folder(g.user["id"])
        stored = f"{uuid.uuid4().hex}.{ext}"
        with open(os.path.join(folder, stored), "wb") as fh:
            fh.write(data)

        old = query("SELECT * FROM vault_documents WHERE user_id = ? AND document_type = ?",
                    (g.user["id"], doc_type), one=True)
        original = re.sub(r"[^\w.\- ]", "_", os.path.basename(file.filename))[:150]
        if old:
            try:
                os.remove(os.path.join(folder, old["stored_name"]))
            except OSError:
                pass
            execute("""UPDATE vault_documents SET original_name=?, stored_name=?, mime_type=?, size_bytes=?,
                       uploaded_at=CURRENT_TIMESTAMP WHERE id=?""",
                    (original, stored, MIME[ext], len(data), old["id"]))
            doc_id = old["id"]
            execute("DELETE FROM document_checks WHERE document_id = ?", (doc_id,))
        else:
            doc_id = execute("""INSERT INTO vault_documents (user_id, document_type, original_name, stored_name,
                                mime_type, size_bytes) VALUES (?,?,?,?,?,?)""",
                             (g.user["id"], doc_type, original, stored, MIME[ext], len(data)))
        result = ai.basic_check(data, MIME[ext], ext)
        save_check(doc_id, result)
        if wants_json:
            return jsonify(ok=True, id=doc_id, name=original, status=result["status"])
        flash(f"{doc_type} saved to your vault.", "success")
        return redirect(nxt)

    def own_document(doc_id):
        doc = query("SELECT * FROM vault_documents WHERE id = ? AND user_id = ?", (doc_id, g.user["id"]), one=True)
        if not doc:
            abort(404)
        return doc

    @app.route("/vault/<int:doc_id>")
    @login_required
    def vault_document(doc_id):
        doc = own_document(doc_id)
        check = query("SELECT * FROM document_checks WHERE document_id = ? ORDER BY id DESC LIMIT 1",
                      (doc_id,), one=True)
        used_in = query("""SELECT DISTINCT p.id, p.name FROM processes p
                           JOIN process_requirements r ON r.process_id = p.id WHERE r.document_name = ?""",
                        (doc["document_type"],))
        return render_template("vault_document.html", doc=doc, check=check, used_in=used_in)

    @app.route("/vault/<int:doc_id>/file")
    @login_required
    def vault_file(doc_id):
        doc = own_document(doc_id)
        return send_from_directory(user_folder(g.user["id"]), doc["stored_name"], mimetype=doc["mime_type"],
                                   download_name=doc["original_name"], as_attachment=request.args.get("dl") == "1")

    @app.route("/vault/<int:doc_id>/verify", methods=["POST"])
    @login_required
    def vault_verify(doc_id):
        doc = own_document(doc_id)
        if not ai.ai_enabled():
            flash("AI verification is not configured on this server.", "warning")
            return redirect(url_for("vault_document", doc_id=doc_id))
        wait = throttle_ai(g.user["id"])
        if wait:
            flash(f"Please wait {wait} seconds and try again.", "warning")
            return redirect(url_for("vault_document", doc_id=doc_id))
        with open(os.path.join(user_folder(g.user["id"]), doc["stored_name"]), "rb") as fh:
            data = fh.read()
        result = ai.ai_verify(data, doc["mime_type"], doc["document_type"], g.user["name"])
        if not result:
            flash("The AI check failed. Your basic file check is still saved.", "danger")
        else:
            save_check(doc_id, result)
            flash("AI check complete.", "success")
        return redirect(url_for("vault_document", doc_id=doc_id))

    @app.route("/vault/<int:doc_id>/delete", methods=["POST"])
    @login_required
    def vault_delete(doc_id):
        doc = own_document(doc_id)
        try:
            os.remove(os.path.join(user_folder(g.user["id"]), doc["stored_name"]))
        except OSError:
            pass
        execute("DELETE FROM vault_documents WHERE id = ?", (doc_id,))
        flash("Document deleted.", "success")
        return redirect(url_for("vault"))

    # ------------------------------------------------------------- profile --
    @app.route("/profile")
    @login_required
    def profile():
        stats = {
            "processes": query("SELECT COUNT(*) AS n FROM user_processes WHERE user_id = ?", (g.user["id"],), one=True)["n"],
            "documents": query("SELECT COUNT(*) AS n FROM vault_documents WHERE user_id = ?", (g.user["id"],), one=True)["n"],
        }
        return render_template("profile.html", stats=stats)

    @app.route("/profile/update", methods=["POST"])
    @login_required
    def profile_update():
        name, phone = request.form.get("name", "").strip(), request.form.get("phone", "").strip()
        if len(name) < 2:
            flash("Name is too short.", "danger")
        elif phone and not PHONE_RE.match(phone):
            flash("Enter a valid phone number.", "danger")
        else:
            execute("UPDATE users SET name = ?, phone = ? WHERE id = ?", (name, phone, g.user["id"]))
            flash("Profile updated.", "success")
        return redirect(url_for("profile"))

    @app.route("/profile/password", methods=["POST"])
    @login_required
    def change_password():
        user = query("SELECT * FROM users WHERE id = ?", (g.user["id"],), one=True)
        old, new = request.form.get("old_password", ""), request.form.get("new_password", "")
        if not check_password_hash(user["password_hash"], old):
            flash("Current password is incorrect.", "danger")
        elif len(new) < 8:
            flash("New password must be at least 8 characters.", "danger")
        else:
            execute("UPDATE users SET password_hash = ? WHERE id = ?", (generate_password_hash(new), user["id"]))
            flash("Password changed.", "success")
        return redirect(url_for("profile"))

    @app.route("/profile/delete", methods=["POST"])
    @login_required
    def delete_account():
        user = query("SELECT * FROM users WHERE id = ?", (g.user["id"],), one=True)
        if not check_password_hash(user["password_hash"], request.form.get("password", "")):
            flash("Password incorrect. Account was not deleted.", "danger")
            return redirect(url_for("profile"))
        import shutil
        shutil.rmtree(user_folder(user["id"]), ignore_errors=True)
        execute("DELETE FROM users WHERE id = ?", (user["id"],))
        session.clear()
        flash("Your account and all uploaded files were deleted.", "success")
        return redirect(url_for("index"))


app = create_app()

if __name__ == "__main__":
    app.run(debug=os.environ.get("FLASK_DEBUG", "1") == "1")
