# RWA Leave Management System (Hourly)

A one-click, self-contained leave management web app with **hourly** requests, **weekend/holiday exclusion**, admin **balance editing**, and optional **email notifications**. No monthly accrual.

## Quick Start
- **Windows:** unzip → double-click `Start-Windows.bat`
- **macOS/Linux:** unzip → double-click `Start-macOS-Linux.command` (or run `bash Start-macOS-Linux.command`)

The script creates a virtualenv, installs dependencies, and opens `http://127.0.0.1:5000`.

### Logins (preloaded)
- Admin — `admin@example.com` / `admin123`
- John Smith — `john@example.com` / `password123` (Annual: 80h, Sick: 40h)
- Jane Doe — `jane@example.com` / `password123` (Annual: 120h, Sick: 20h)

### Configure (optional)
Copy `.env.example` to `.env` and edit:
- `HOLIDAYS` — comma-separated `YYYY-MM-DD`
- `WORKDAY_HOURS` — default 8
- `MAIL_*` — set to enable email notifications

### Features
- Hour-based requests (capacity limited by working days × workday hours)
- Weekends/holidays excluded automatically
- Admin can edit balances in the web UI
- Email notifications for approvals/rejections (if mail configured)
- CSV export and company calendar view

### No automatic monthly accrual (as requested)
