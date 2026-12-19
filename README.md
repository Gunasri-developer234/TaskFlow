# TaskFlow — Python Full Stack Project & Delivery Management System

TaskFlow is a professional SaaS-style project management application built with Python Flask, SQLite, HTML/CSS/JavaScript and REST APIs.

## Features
- Secure registration/login with hashed passwords and sessions
- Relational database with users, projects, tasks and activity records
- Dashboard with live project/task metrics
- Project creation and deletion
- Task creation with priority, status, assignee and due date
- Kanban workflow: To Do → In Progress → Review → Done
- Team directory
- Analytics for status and priority distribution
- REST endpoints: `/api/tasks` and `/api/stats`
- Automatic 5-second dashboard stats polling
- Responsive SaaS-style UI

## Run
```bash
python -m venv venv
# Windows
venv\\Scripts\\activate
# macOS/Linux
source venv/bin/activate
pip install -r requirements.txt
python app.py
```
Open http://127.0.0.1:5000

Demo account: `admin@taskflow.local` / `Admin@123`

The SQLite database (`taskflow.db`) is created automatically on first start.
