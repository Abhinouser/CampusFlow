# CampusFlow — Teacher Student Management System

A locally run, teacher-facing Django application for maintaining student records and classroom work. It uses SQLite and does not require an external database service or paid API.

## Included features

- Teacher registration, login, profile editing and password change.
- Dashboard with student totals, class breakdown, GPA and today's attendance summary.
- Student CRUD: add, view, edit, delete, search and filter student profiles.
- Class and subject management.
- Daily attendance register with Present, Absent and Leave statuses; monthly attendance summary.
- Gradebook with marks, automatic percentage and letter grade, pass/fail status, and edit/delete actions.
- Optional fee accounts, payment recording, paid/partial/pending balances and payment history.
- Student, attendance and academic reports with Excel and PDF export.
- Student and grade JSON endpoints with an OpenAPI/Swagger reference page.
- Local SQLite database and student photo uploads.

## Requirements

- Python 3.10 or later
- Packages listed in `requirements.txt`

## Run on Windows

Open PowerShell in the folder containing `manage.py`, then run:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py runserver
```

Open `http://127.0.0.1:8000/` and create a teacher account from the registration link.

If PowerShell blocks activation, run the commands using Command Prompt instead:

```bat
.venv\Scripts\activate.bat
```

## Optional sample data

```powershell
python manage.py seed_students
```

Django admin is also available after creating a superuser:

```powershell
python manage.py createsuperuser
```

Then visit `http://127.0.0.1:8000/admin/`.

## Database note

The included SQLite database is retained from the supplied project. Run `python manage.py migrate` after extracting the project so the latest migration is applied without manually deleting the database. Back up `db.sqlite3` before making substantial changes.

## Development note

This project is configured for local development (`DEBUG=True`). Do not expose it directly to the public internet without production security configuration.
