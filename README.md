# Smart Library Management System

A full-stack library management system built with Django, covering the complete borrowing
lifecycle for three roles — **Student**, **Librarian**, and **Admin** — with QR/barcode-based
issuing, e-book reading, fines and payments, study room reservations, reading analytics, and a
leaderboard, wrapped in a warm "reading room" themed UI with full dark mode support.

## Folder Structure

```
Smart-Library-Management-System/
├── manage.py
├── requirements.txt
├── .gitignore
├── README.md
├── smartlib/              # Django project settings, root URLs, WSGI/ASGI
├── app/                   # The main application
│   ├── models.py          # All database models
│   ├── views.py           # All views (public, auth, student, admin/librarian)
│   ├── forms.py           # All forms
│   ├── urls.py             # App URL routing
│   ├── admin.py            # Django admin registrations
│   ├── utils.py            # QR/barcode generation, PDFs, recommendations, streaks
│   ├── signals.py          # Notification-triggering signals
│   ├── context_processors.py
│   └── management/commands/
│       ├── seed_demo_data.py     # Seeds categories, books, and demo accounts
│       └── send_due_reminders.py # Cron-ready due-date reminder command
├── templates/              # All HTML templates (home, auth, student, admin, ebooks)
├── static/
│   ├── css/                # style.css, dashboard.css, brightmode.css
│   └── js/                 # script.js, search.js, charts.js
├── media/                   # User-uploaded files (covers, e-books, QR codes, receipts...)
├── database/                # SQLite database file lives here by default
└── reports/                  # Scratch space for generated PDF reports/receipts
```

## Design Decisions

A few places where this project adapts the original spec to standard, supported Django
practice rather than fighting the framework:

- **One `User` model with a `role` field**, instead of separate `Admins`/`Librarians`/`Students`
  tables. This is the idiomatic way to do role-based access in Django (`AUTH_USER_MODEL`), and
  it keeps authentication, permissions, and the admin site working out of the box. `role_required()`
  in `app/utils.py` is the decorator that enforces per-view access by role.
- **SQLite by default, MySQL optional.** The system runs instantly with zero database setup.
  Setting `USE_MYSQL=True` (plus `DB_NAME`/`DB_USER`/`DB_PASSWORD`/`DB_HOST`/`DB_PORT`) switches
  to MySQL for production, matching the original spec. See "Using MySQL" below.
- **QR codes and barcodes are generated automatically.** Every time a `Book` is saved for the
  first time, `Book.save()` calls into `app/utils.py` to generate both a QR code (encoding the
  book's ID/ISBN) and a Code128 barcode, storing both as images on the book record. These are
  used both for display and for the librarian "Quick Issue / Quick Return" scan console.
- **Django's built-in admin site lives at `/django-admin/`** so it doesn't clash with this
  project's own `/admin-panel/` dashboard built for Admins and Librarians.
- **Email defaults to the console backend** (prints to the terminal) so notifications work
  without any mail server configured. Set real `EMAIL_*` environment variables for production.

## Setup

1. **Create a virtual environment and install dependencies:**
   ```bash
   python -m venv venv
   source venv/bin/activate   # venv\Scripts\activate on Windows
   pip install -r requirements.txt
   ```

2. **Apply migrations:**
   ```bash
   python manage.py migrate
   ```

3. **Seed demo data** (categories, sample books with auto-generated QR/barcodes, and demo
   accounts):
   ```bash
   python manage.py seed_demo_data
   ```

4. **(Optional) Create your own superuser** in addition to the seeded admin:
   ```bash
   python manage.py createsuperuser
   ```

5. **Run the development server:**
   ```bash
   python manage.py runserver
   ```
   Visit `http://127.0.0.1:8000/`.

### Demo Accounts

| Role      | Username     | Password         |
|-----------|--------------|------------------|
| Admin     | `admin`      | `Admin@123`      |
| Librarian | `librarian1` | `Librarian@123`  |
| Student   | `student1`   | `Student@123`    |

### Using MySQL

By default the project uses SQLite (`database/library.db`) so it runs with no extra setup.
To use MySQL instead:

```bash
pip install mysqlclient   # requires MySQL client dev headers on your system first
export USE_MYSQL=True
export DB_NAME=smart_library
export DB_USER=root
export DB_PASSWORD=yourpassword
export DB_HOST=localhost
export DB_PORT=3306
python manage.py migrate
python manage.py seed_demo_data
```

`mysqlclient` needs system-level build tools to install (e.g. on Debian/Ubuntu:
`sudo apt-get install default-libmysqlclient-dev pkg-config`; on macOS:
`brew install mysql-client pkg-config`). It was not installed in the environment this project
was built in, so the MySQL path hasn't been live-tested here — the SQLite path has been fully
tested end to end.

## Features

**Public** — homepage with featured books and category browsing, full-text search with live
autocomplete in the navbar, book detail pages with ratings and reviews, an About and Contact page.

**Student** — register/login with profile photo, personal dashboard (active loans, overdue
count, wishlist, fines, notifications), search and borrow/return books, wishlist, leave star
ratings and reviews, AI-style personalized recommendations (category-frequency based with a
popular-books fallback), read e-books in-browser, reading streak tracking, monthly reading
analytics with charts, a reading leaderboard, study room seat reservations with clash detection,
pay fines online and download PDF receipts and borrow slips.

**Admin / Librarian** — dashboard with KPIs (books, students, issued/returned/overdue, fines
collected/pending), full book CRUD with cover images and optional e-book uploads, low-stock
alerts, manage student and librarian accounts (activate/deactivate, create librarian accounts),
manage and settle fines (auto-generates a PDF receipt on payment), popular-books and overdue
reports with a one-click PDF export, view all study room reservations, and a **Quick Issue /
Quick Return console** for scanning a book's QR code (or typing its ID/ISBN) to issue or return
it instantly at the front desk.

**Cross-cutting** — automatic QR code + Code128 barcode generation for every book, dark mode
(persisted via `localStorage`, toggle in the navbar), in-app notifications for due dates, returns,
fines, and reservations, and a cron-ready management command for due-date email reminders.

### Running the due-date reminder job

`send_due_reminders` finds books due in 2 days and notifies their borrowers (in-app + email).
Run it manually, or schedule it with cron for daily execution:
```bash
python manage.py send_due_reminders
```
Example crontab entry (runs daily at 8am):
```
0 8 * * * cd /path/to/Smart-Library-Management-System && /path/to/venv/bin/python manage.py send_due_reminders
```

## Configuration

A few behaviors are tunable via Django settings in `smartlib/settings.py`:

- `LOAN_PERIOD_DAYS` (default `14`) — days a book may be borrowed before it's due.
- `FINE_PER_DAY` (default `5`) — fine charged per day overdue.
- `MAX_BOOKS_PER_STUDENT` (default `5`) — maximum books a student can have borrowed at once.

## Tech Stack

Django 4.x, SQLite/MySQL, Bootstrap 5, Font Awesome, Chart.js, Pillow, `qrcode`,
`python-barcode`, ReportLab (for PDF genxcvbnmeration).
