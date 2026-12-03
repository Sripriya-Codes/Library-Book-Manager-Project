# BookNest: Library Book Manager

A library management desktop app built with **Python and Flet**, using a shared **PostgreSQL** database (Prisma Postgres) through **SQLAlchemy**.

## Features

- Landing page, signup, login and logout (passwords hashed with bcrypt)
- Dashboard with live statistics, a 7-day issue chart and recent activity
- Book management: add, edit, delete, search, filter by category, sort, details, active toggle, multiple copies per title
- Student management: register, edit, deactivate/delete, search, details with current books and history
- Issue books: validation of availability, inactive students, dates and per-student limit
- Return books: overdue days and fine calculation (editable before confirming)
- Transaction history: search, status filter, date range, sorting, CSV export
- Reports: 8 reports with CSV export
- Settings: library details, loan days, fine per day, max books per student, database backup and restore

## Screenshots

### Dashboard
![Dashboard:](screenshots/01_dashboard.png)

### Book Management
![Book Management:](screenshots/02_books.png)

### Issue and Return
![Issue and Return:](screenshots/03_issue_return.png)

## Requirements

- Python 3.10 or newer
- A PostgreSQL database (optional, see below)

## Setup (Windows Command Prompt)

```
cd Library_Manager
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
```

Open `.env` and set `DATABASE_URL` to your PostgreSQL connection string, for example:

```
DATABASE_URL=postgres://USER:PASSWORD@HOST:5432/postgres?sslmode=require
```

**No PostgreSQL?** Leave `DATABASE_URL` empty and the app creates a local SQLite file (`library_dev.db`) so you can try it immediately.

## Run

```
python main.py
```

Tables are created automatically on first start. Existing data is never deleted or overwritten at startup.

## Project structure

| File | Purpose |
|---|---|
| `main.py` | App start, screen switching, sidebar navigation |
| `screens.py` | Landing page, login and signup screens |
| `theme.py` | Colors, gradients, shadows, shared UI helpers |
| `database.py` | Database connection (reads `DATABASE_URL` from `.env`) |
| `models.py` | SQLAlchemy tables |
| `auth.py` | Signup / login logic |
| `dashboard.py` | Dashboard page and statistics |
| `books.py` | Book management |
| `students.py` | Student management |
| `circulation.py` | Issue Books and Return Books |
| `transactions.py` | Transaction History |
| `reports.py` | Reports and CSV export |
| `settings.py` | Settings page and settings storage |
| `backup.py` | Backup and restore |

## Shared database

Local and deployed copies of the app read the same hosted PostgreSQL database, so books added in one place appear in the other. This needs an internet connection. Database credentials live only in `.env`, which is never committed or shared.

## Backup and restore

Settings > Database backup creates a JSON backup in `backups/`. Restoring asks for confirmation and first saves a safety backup of the current data.

## Notes

- Fine = overdue days x fine per day x number of copies; the operator can edit it before confirming a return.
- Books and students with transaction history cannot be deleted; use the Active toggle instead.

## Copyright

© 2026 BookNest. All rights reserved. Designed and developed by D. Sripriya.