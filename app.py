from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify
from werkzeug.security import generate_password_hash, check_password_hash
from functools import wraps
from datetime import datetime
import sqlite3
import os

# ============================================================
# APPLICATION CONFIGURATION
# ============================================================

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "taskflow.db")

app = Flask(__name__)

app.config["SECRET_KEY"] = os.environ.get(
    "TASKFLOW_SECRET",
    "taskflow-dev-secret-change-me"
)


# ============================================================
# DATABASE CONNECTION
# ============================================================

def db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


# ============================================================
# DATABASE INITIALIZATION
# ============================================================

def init_db():
    conn = db()

    conn.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'Member',
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS projects (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            description TEXT DEFAULT '',
            owner_id INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'Active',
            created_at TEXT NOT NULL,

            FOREIGN KEY(owner_id)
                REFERENCES users(id)
                ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS tasks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            description TEXT DEFAULT '',
            project_id INTEGER NOT NULL,
            assignee_id INTEGER,
            priority TEXT NOT NULL DEFAULT 'Medium',
            status TEXT NOT NULL DEFAULT 'To Do',
            due_date TEXT,
            created_at TEXT NOT NULL,

            FOREIGN KEY(project_id)
                REFERENCES projects(id)
                ON DELETE CASCADE,

            FOREIGN KEY(assignee_id)
                REFERENCES users(id)
                ON DELETE SET NULL
        );

        CREATE TABLE IF NOT EXISTS activity (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            message TEXT NOT NULL,
            created_at TEXT NOT NULL,

            FOREIGN KEY(user_id)
                REFERENCES users(id)
                ON DELETE SET NULL
        );
    """)

    # --------------------------------------------------------
    # CREATE DEMO ADMIN ACCOUNT
    # --------------------------------------------------------

    admin = conn.execute(
        "SELECT id FROM users WHERE email=?",
        ("admin@taskflow.local",)
    ).fetchone()

    if not admin:

        cursor = conn.execute(
            """
            INSERT INTO users
            (name, email, password_hash, role, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                "TaskFlow Admin",
                "admin@taskflow.local",
                generate_password_hash("Admin@123"),
                "Admin",
                datetime.now().isoformat(timespec="seconds")
            )
        )

        admin_id = cursor.lastrowid

        # ----------------------------------------------------
        # DEMO PROJECT
        # ----------------------------------------------------

        cursor = conn.execute(
            """
            INSERT INTO projects
            (name, description, owner_id, status, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                "Website Redesign",
                "Q4 product website delivery workspace.",
                admin_id,
                "Active",
                datetime.now().isoformat(timespec="seconds")
            )
        )

        project_id = cursor.lastrowid

        # ----------------------------------------------------
        # DEMO TASKS
        # ----------------------------------------------------

        demo_tasks = [
            ("Create landing page", "High", "In Progress"),
            ("Prepare mobile layout", "Medium", "To Do"),
            ("QA production build", "Low", "Review"),
            ("Publish release notes", "Medium", "Done")
        ]

        for title, priority, status in demo_tasks:

            conn.execute(
                """
                INSERT INTO tasks
                (
                    title,
                    description,
                    project_id,
                    assignee_id,
                    priority,
                    status,
                    due_date,
                    created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    title,
                    "Demo task for the TaskFlow workspace.",
                    project_id,
                    admin_id,
                    priority,
                    status,
                    None,
                    datetime.now().date().isoformat()
                )
            )

        # ----------------------------------------------------
        # INITIAL ACTIVITY
        # ----------------------------------------------------

        conn.execute(
            """
            INSERT INTO activity
            (user_id, message, created_at)
            VALUES (?, ?, ?)
            """,
            (
                admin_id,
                "Workspace initialized with a demo project.",
                datetime.now().isoformat(timespec="seconds")
            )
        )

    conn.commit()
    conn.close()


# ============================================================
# LOGIN PROTECTION
# ============================================================

def login_required(fn):

    @wraps(fn)
    def wrapper(*args, **kwargs):

        if "user_id" not in session:
            return redirect(url_for("login"))

        return fn(*args, **kwargs)

    return wrapper


# ============================================================
# CURRENT USER
# ============================================================

def current_user():

    if "user_id" not in session:
        return None

    conn = db()

    user = conn.execute(
        "SELECT * FROM users WHERE id=?",
        (session["user_id"],)
    ).fetchone()

    conn.close()

    return user


# ============================================================
# ACTIVITY LOGGER
# ============================================================

def log_activity(user_id, message):

    conn = db()

    conn.execute(
        """
        INSERT INTO activity
        (user_id, message, created_at)
        VALUES (?, ?, ?)
        """,
        (
            user_id,
            message,
            datetime.now().isoformat(timespec="seconds")
        )
    )

    conn.commit()
    conn.close()


# ============================================================
# TEMPLATE CONTEXT
# ============================================================

@app.context_processor
def inject_user():

    return {
        "current_user": current_user()
    }


# ============================================================
# HOME / LANDING PAGE
# ============================================================

@app.route("/")
def home():

    if "user_id" in session:
        return redirect(url_for("dashboard"))

    return render_template("landing.html")


# ============================================================
# REGISTER
# ============================================================

@app.route("/register", methods=["GET", "POST"])
def register():

    if request.method == "POST":

        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        if not name or not email or len(password) < 6:

            flash(
                "Enter a name, valid email and password of at least 6 characters.",
                "danger"
            )

            return render_template("register.html")

        conn = db()

        try:

            cursor = conn.execute(
                """
                INSERT INTO users
                (name, email, password_hash, role, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    name,
                    email,
                    generate_password_hash(password),
                    "Member",
                    datetime.now().isoformat(timespec="seconds")
                )
            )

            user_id = cursor.lastrowid

            conn.commit()

        except sqlite3.IntegrityError:

            conn.close()

            flash(
                "An account with that email already exists.",
                "danger"
            )

            return render_template("register.html")

        conn.close()

        session["user_id"] = user_id

        log_activity(
            user_id,
            f"{name} joined TaskFlow."
        )

        return redirect(url_for("dashboard"))

    return render_template("register.html")


# ============================================================
# LOGIN
# ============================================================

@app.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "POST":

        email = request.form.get(
            "email",
            ""
        ).strip().lower()

        password = request.form.get(
            "password",
            ""
        )

        conn = db()

        user = conn.execute(
            "SELECT * FROM users WHERE email=?",
            (email,)
        ).fetchone()

        conn.close()

        if user and check_password_hash(
            user["password_hash"],
            password
        ):

            session.clear()

            session["user_id"] = user["id"]

            log_activity(
                user["id"],
                f'{user["name"]} signed in.'
            )

            return redirect(url_for("dashboard"))

        flash(
            "Invalid email or password.",
            "danger"
        )

    return render_template("login.html")


# ============================================================
# LOGOUT
# ============================================================

@app.route("/logout")
def logout():

    session.clear()

    return redirect(url_for("home"))


# ============================================================
# DASHBOARD
# ============================================================

@app.route("/dashboard")
@login_required
def dashboard():

    conn = db()

    # --------------------------------------------------------
    # DASHBOARD STATISTICS
    # --------------------------------------------------------

    stats = {

        "projects": conn.execute(
            """
            SELECT COUNT(*) c
            FROM projects
            WHERE owner_id=?
            """,
            (session["user_id"],)
        ).fetchone()["c"],

        "tasks": conn.execute(
            """
            SELECT COUNT(*) c
            FROM tasks t
            JOIN projects p
                ON t.project_id = p.id
            WHERE p.owner_id=?
            """,
            (session["user_id"],)
        ).fetchone()["c"],

        "done": conn.execute(
            """
            SELECT COUNT(*) c
            FROM tasks t
            JOIN projects p
                ON t.project_id = p.id
            WHERE p.owner_id=?
              AND t.status='Done'
            """,
            (session["user_id"],)
        ).fetchone()["c"],

        "overdue": conn.execute(
            """
            SELECT COUNT(*) c
            FROM tasks t
            JOIN projects p
                ON t.project_id = p.id
            WHERE p.owner_id=?
              AND t.due_date < date('now')
              AND t.status!='Done'
            """,
            (session["user_id"],)
        ).fetchone()["c"]
    }

    # --------------------------------------------------------
    # PROJECTS
    # --------------------------------------------------------

    projects = conn.execute(
        """
        SELECT
            p.*,
            COUNT(t.id) task_count
        FROM projects p
        LEFT JOIN tasks t
            ON t.project_id = p.id
        WHERE p.owner_id=?
        GROUP BY p.id
        ORDER BY p.id DESC
        """,
        (session["user_id"],)
    ).fetchall()

    # --------------------------------------------------------
    # RECENT ACTIVITY
    # --------------------------------------------------------

    activity = conn.execute(
        """
        SELECT
            a.*,
            u.name
        FROM activity a
        LEFT JOIN users u
            ON a.user_id = u.id
        ORDER BY a.id DESC
        LIMIT 7
        """
    ).fetchall()

    conn.close()

    return render_template(
        "dashboard.html",
        stats=stats,
        projects=projects,
        activity=activity
    )


# ============================================================
# PROJECTS
# ============================================================

@app.route("/projects", methods=["GET", "POST"])
@login_required
def projects():

    conn = db()

    if request.method == "POST":

        name = request.form.get(
            "name",
            ""
        ).strip()

        description = request.form.get(
            "description",
            ""
        ).strip()

        if name:

            conn.execute(
                """
                INSERT INTO projects
                (name, description, owner_id, status, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    name,
                    description,
                    session["user_id"],
                    "Active",
                    datetime.now().isoformat(timespec="seconds")
                )
            )

            conn.commit()
            conn.close()

            log_activity(
                session["user_id"],
                f'Created project "{name}".'
            )

            flash(
                "Project created.",
                "success"
            )

            return redirect(url_for("projects"))

        flash(
            "Project name is required.",
            "danger"
        )

    rows = conn.execute(
        """
        SELECT
            p.*,
            COUNT(t.id) task_count
        FROM projects p
        LEFT JOIN tasks t
            ON t.project_id = p.id
        WHERE p.owner_id=?
        GROUP BY p.id
        ORDER BY p.id DESC
        """,
        (session["user_id"],)
    ).fetchall()

    conn.close()

    return render_template(
        "projects.html",
        projects=rows
    )


# ============================================================
# DELETE PROJECT
# ============================================================

@app.route(
    "/projects/<int:project_id>/delete",
    methods=["POST"]
)
@login_required
def delete_project(project_id):

    conn = db()

    row = conn.execute(
        """
        SELECT name
        FROM projects
        WHERE id=?
          AND owner_id=?
        """,
        (
            project_id,
            session["user_id"]
        )
    ).fetchone()

    if row:

        conn.execute(
            "DELETE FROM projects WHERE id=?",
            (project_id,)
        )

        conn.commit()

        log_activity(
            session["user_id"],
            f'Deleted project "{row["name"]}".'
        )

        flash(
            "Project deleted.",
            "success"
        )

    else:

        flash(
            "Project not found.",
            "danger"
        )

    conn.close()

    return redirect(url_for("projects"))


# ============================================================
# TASKS
# ============================================================

@app.route("/tasks")
@login_required
def tasks():

    conn = db()

    rows = conn.execute(
        """
        SELECT
            t.*,
            p.name project_name,
            u.name assignee_name
        FROM tasks t
        JOIN projects p
            ON t.project_id = p.id
        LEFT JOIN users u
            ON t.assignee_id = u.id
        WHERE p.owner_id=?
        ORDER BY
            CASE t.priority
                WHEN 'High' THEN 1
                WHEN 'Medium' THEN 2
                ELSE 3
            END,
            t.id DESC
        """,
        (session["user_id"],)
    ).fetchall()

    projects = conn.execute(
        """
        SELECT *
        FROM projects
        WHERE owner_id=?
        ORDER BY name
        """,
        (session["user_id"],)
    ).fetchall()

    users = conn.execute(
        """
        SELECT id, name
        FROM users
        ORDER BY name
        """
    ).fetchall()

    conn.close()

    return render_template(
        "tasks.html",
        tasks=rows,
        projects=projects,
        users=users
    )


# ============================================================
# CREATE TASK
# ============================================================

@app.route(
    "/tasks/create",
    methods=["POST"]
)
@login_required
def create_task():

    title = request.form.get(
        "title",
        ""
    ).strip()

    project_id = request.form.get(
        "project_id"
    )

    priority = request.form.get(
        "priority",
        "Medium"
    )

    status = request.form.get(
        "status",
        "To Do"
    )

    due_date = request.form.get(
        "due_date"
    ) or None

    assignee_id = request.form.get(
        "assignee_id"
    ) or None

    conn = db()

    valid_project = None

    if project_id:

        valid_project = conn.execute(
            """
            SELECT id
            FROM projects
            WHERE id=?
              AND owner_id=?
            """,
            (
                project_id,
                session["user_id"]
            )
        ).fetchone()

    if not title or not valid_project:

        conn.close()

        flash(
            "Task title and valid project are required.",
            "danger"
        )

        return redirect(url_for("tasks"))

    conn.execute(
        """
        INSERT INTO tasks
        (
            title,
            description,
            project_id,
            assignee_id,
            priority,
            status,
            due_date,
            created_at
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            title,
            request.form.get(
                "description",
                ""
            ).strip(),
            project_id,
            assignee_id,
            priority,
            status,
            due_date,
            datetime.now().isoformat(timespec="seconds")
        )
    )

    conn.commit()
    conn.close()

    log_activity(
        session["user_id"],
        f'Created task "{title}".'
    )

    return redirect(url_for("tasks"))


# ============================================================
# UPDATE TASK STATUS
# ============================================================

@app.route(
    "/tasks/<int:task_id>/status",
    methods=["POST"]
)
@login_required
def update_status(task_id):

    status = request.form.get(
        "status",
        "To Do"
    )

    allowed_statuses = {
        "To Do",
        "In Progress",
        "Review",
        "Done"
    }

    if status not in allowed_statuses:

        return jsonify({
            "ok": False,
            "error": "Invalid status"
        }), 400

    conn = db()

    row = conn.execute(
        """
        SELECT
            t.title
        FROM tasks t
        JOIN projects p
            ON t.project_id = p.id
        WHERE t.id=?
          AND p.owner_id=?
        """,
        (
            task_id,
            session["user_id"]
        )
    ).fetchone()

    if not row:

        conn.close()

        return jsonify({
            "ok": False,
            "error": "Task not found"
        }), 404

    conn.execute(
        """
        UPDATE tasks
        SET status=?
        WHERE id=?
        """,
        (
            status,
            task_id
        )
    )

    conn.commit()
    conn.close()

    log_activity(
        session["user_id"],
        f'Moved "{row["title"]}" to {status}.'
    )

    return jsonify({
        "ok": True,
        "status": status
    })


# ============================================================
# KANBAN BOARD
# ============================================================

@app.route("/kanban")
@login_required
def kanban():

    conn = db()

    rows = conn.execute(
        """
        SELECT
            t.*,
            p.name project_name,
            u.name assignee_name
        FROM tasks t
        JOIN projects p
            ON t.project_id = p.id
        LEFT JOIN users u
            ON t.assignee_id = u.id
        WHERE p.owner_id=?
        ORDER BY t.id DESC
        """,
        (session["user_id"],)
    ).fetchall()

    conn.close()

    return render_template(
        "kanban.html",
        tasks=rows
    )


# ============================================================
# TEAM
# ============================================================

@app.route("/team")
@login_required
def team():

    conn = db()

    users = conn.execute(
        """
        SELECT
            id,
            name,
            email,
            role,
            created_at
        FROM users
        ORDER BY name
        """
    ).fetchall()

    conn.close()

    return render_template(
        "team.html",
        users=users
    )


# ============================================================
# ANALYTICS
# ============================================================

@app.route("/analytics")
@login_required
def analytics():

    conn = db()

    # --------------------------------------------------------
    # IMPORTANT FIX:
    #
    # Both tasks and projects can contain a "status" field.
    # Therefore we explicitly use t.status.
    # --------------------------------------------------------

    counts = conn.execute(
        """
        SELECT
            t.status,
            COUNT(*) c
        FROM tasks t
        JOIN projects p
            ON t.project_id = p.id
        WHERE p.owner_id=?
        GROUP BY t.status
        """,
        (session["user_id"],)
    ).fetchall()

    # --------------------------------------------------------
    # PRIORITY ANALYTICS
    # --------------------------------------------------------

    priorities = conn.execute(
        """
        SELECT
            t.priority,
            COUNT(*) c
        FROM tasks t
        JOIN projects p
            ON t.project_id = p.id
        WHERE p.owner_id=?
        GROUP BY t.priority
        """,
        (session["user_id"],)
    ).fetchall()

    conn.close()

    return render_template(
        "analytics.html",
        counts=counts,
        priorities=priorities
    )


# ============================================================
# REST API - TASKS
# ============================================================

@app.route("/api/tasks")
@login_required
def api_tasks():

    conn = db()

    rows = conn.execute(
        """
        SELECT
            t.id,
            t.title,
            t.status,
            t.priority,
            t.due_date,
            p.name project
        FROM tasks t
        JOIN projects p
            ON t.project_id = p.id
        WHERE p.owner_id=?
        ORDER BY t.id DESC
        """,
        (session["user_id"],)
    ).fetchall()

    conn.close()

    return jsonify([
        dict(row)
        for row in rows
    ])


# ============================================================
# REST API - STATISTICS
# ============================================================

@app.route("/api/stats")
@login_required
def api_stats():

    conn = db()

    # --------------------------------------------------------
    # IMPORTANT FIX:
    # Explicitly use t.status because both joined tables
    # may contain a status column.
    # --------------------------------------------------------

    rows = conn.execute(
        """
        SELECT
            t.status,
            COUNT(*) c
        FROM tasks t
        JOIN projects p
            ON t.project_id = p.id
        WHERE p.owner_id=?
        GROUP BY t.status
        """,
        (session["user_id"],)
    ).fetchall()

    conn.close()

    return jsonify({
        row["status"]: row["c"]
        for row in rows
    })


# ============================================================
# 404 ERROR
# ============================================================

@app.errorhandler(404)
def not_found(_):

    return render_template(
        "404.html"
    ), 404


# ============================================================
# APPLICATION START
# ============================================================

if __name__ == "__main__":

    init_db()

    app.run(
        host="127.0.0.1",
        port=5000,
        debug=True
    )