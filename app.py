from flask import Flask, render_template, redirect, url_for, flash, request, jsonify, send_file
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from flask_mail import Mail, Message
from werkzeug.security import generate_password_hash, check_password_hash
from sqlalchemy import create_engine, select, func
from sqlalchemy.orm import Session, sessionmaker
from datetime import datetime
import csv, io

from config import Config
from models import Base, User, Role, LeaveRequest, LeaveBalance, LeaveType, LeaveStatus
from forms import LoginForm, LeaveRequestForm, UserForm
from utils import workdays_between

app = Flask(__name__)
app.config.from_object(Config)
mail = Mail(app)

engine = create_engine(app.config["SQLALCHEMY_DATABASE_URI"], echo=False, future=True)
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False, future=True)

# create tables
Base.metadata.create_all(engine)

login_manager = LoginManager(app)
login_manager.login_view = "login"

@login_manager.user_loader
def load_user(user_id: str):
    with SessionLocal() as db:
        return db.get(User, int(user_id))

def seed_users():
    with SessionLocal() as db:
        count = db.scalar(select(func.count(User.id)))
        if count == 0:
            admin = User(
                email="admin@example.com",
                name="Admin",
                password_hash=generate_password_hash("admin123"),
                role=Role.admin
            )
            john = User(
                email="john@example.com",
                name="John Smith",
                password_hash=generate_password_hash("password123"),
                role=Role.employee
            )
            jane = User(
                email="jane@example.com",
                name="Jane Doe",
                password_hash=generate_password_hash("password123"),
                role=Role.employee
            )
            db.add_all([admin, john, jane]); db.flush()
            db.add_all([
                LeaveBalance(user_id=admin.id, annual_hours=160.0, sick_hours=80.0),
                LeaveBalance(user_id=john.id, annual_hours=80.0, sick_hours=40.0),
                LeaveBalance(user_id=jane.id, annual_hours=120.0, sick_hours=20.0),
            ])
            db.commit()
seed_users()

def role_required(*roles):
    def decorator(view):
        from functools import wraps
        @wraps(view)
        def wrapper(*args, **kwargs):
            if not current_user.is_authenticated:
                return login_manager.unauthorized()
            if current_user.role.value not in roles:
                flash("You do not have permission to access this page.", "warning")
                return redirect(url_for("dashboard"))
            return view(*args, **kwargs)
        return wrapper
    return decorator

@app.route("/login", methods=["GET", "POST"])
def login():
    form = LoginForm()
    if form.validate_on_submit():
        with SessionLocal() as db:
            user = db.scalar(select(User).where(User.email == form.email.data.lower().strip()))
            if user and check_password_hash(user.password_hash, form.password.data):
                login_user(user)
                flash("Welcome back!", "success")
                return redirect(url_for("dashboard"))
        flash("Invalid credentials.", "danger")
    return render_template("login.html", form=form)

@app.route("/logout")
@login_required
def logout():
    logout_user()
    return redirect(url_for("login"))

@app.route("/")
@login_required
def dashboard():
    with SessionLocal() as db:
        user = db.get(User, current_user.id)
        recent = db.scalars(
            select(LeaveRequest).where(LeaveRequest.user_id==current_user.id).order_by(LeaveRequest.created_at.desc()).limit(5)
        ).all()
        balance = db.scalar(select(LeaveBalance).where(LeaveBalance.user_id==current_user.id))
        pending_count = db.scalar(select(func.count(LeaveRequest.id)).where(LeaveRequest.status==LeaveStatus.pending))
    return render_template("dashboard.html", user=user, recent=recent, balance=balance, pending_count=pending_count, workday_hours=app.config["WORKDAY_HOURS"])

@app.route("/request/new", methods=["GET","POST"])
@login_required
def new_request():
    form = LeaveRequestForm()
    if form.validate_on_submit():
        sd = form.start_date.data
        ed = form.end_date.data
        hours_requested = float(form.hours.data)
        workdays = workdays_between(sd, ed)
        capacity = workdays * app.config["WORKDAY_HOURS"]
        if capacity <= 0:
            flash("Selected dates include no working days. Pick a range with at least one weekday that isn't a holiday.", "warning")
            return render_template("new_request.html", form=form, workday_hours=app.config["WORKDAY_HOURS"])
        if hours_requested > capacity:
            flash(f"Requested {hours_requested}h exceeds working-day capacity {capacity}h for this range. Reduce hours or change dates.", "warning")
            return render_template("new_request.html", form=form, workday_hours=app.config["WORKDAY_HOURS"])
        with SessionLocal() as db:
            r = LeaveRequest(
                user_id=current_user.id,
                leave_type=form.leave_type.data,
                start_date=sd,
                end_date=ed,
                hours=hours_requested,
                reason=form.reason.data or ""
            )
            db.add(r); db.commit()
        flash(f"Leave request submitted for {hours_requested} hour(s).", "success")
        return redirect(url_for("my_requests"))
    return render_template("new_request.html", form=form, workday_hours=app.config["WORKDAY_HOURS"])

@app.route("/requests")
@login_required
def my_requests():
    with SessionLocal() as db:
        if current_user.role in (Role.manager, Role.admin):
            reqs = db.scalars(select(LeaveRequest).order_by(LeaveRequest.created_at.desc())).all()
        else:
            reqs = db.scalars(select(LeaveRequest).where(LeaveRequest.user_id==current_user.id).order_by(LeaveRequest.created_at.desc())).all()
    return render_template("requests.html", reqs=reqs)

def maybe_send_email(to, subject, body):
    if not app.config.get("MAIL_SERVER") or not to:
        return
    try:
        msg = Message(subject=subject, recipients=[to], body=body)
        mail.send(msg)
    except Exception:
        pass

@app.post("/requests/<int:req_id>/approve")
@login_required
@role_required("manager", "admin")
def approve_request(req_id):
    from sqlalchemy import select
    with SessionLocal() as db:
        req = db.get(LeaveRequest, req_id)
        if not req or req.status != LeaveStatus.pending:
            flash("Invalid request.", "warning")
            return redirect(url_for("my_requests"))
        bal = db.scalar(select(LeaveBalance).where(LeaveBalance.user_id==req.user_id))
        if req.leave_type.value == "annual":
            if bal.annual_hours < req.hours:
                flash("Insufficient annual leave balance (hours).", "danger")
                return redirect(url_for("my_requests"))
            bal.annual_hours -= req.hours
        else:
            if bal.sick_hours < req.hours:
                flash("Insufficient sick leave balance (hours).", "danger")
                return redirect(url_for("my_requests"))
            bal.sick_hours -= req.hours
        req.status = LeaveStatus.approved
        req.decided_at = datetime.utcnow()
        db.commit()

        user = db.get(User, req.user_id)
        maybe_send_email(user.email, "Leave Approved",
            f"Your {req.leave_type.value} leave {req.start_date} to {req.end_date} ({req.hours} hours) was approved.")
        flash("Request approved and balance updated.", "success")
    return redirect(url_for("my_requests"))

@app.post("/requests/<int:req_id>/reject")
@login_required
@role_required("manager", "admin")
def reject_request(req_id):
    with SessionLocal() as db:
        req = db.get(LeaveRequest, req_id)
        if not req or req.status != LeaveStatus.pending:
            flash("Invalid request.", "warning")
            return redirect(url_for("my_requests"))
        req.status = LeaveStatus.rejected
        req.decided_at = datetime.utcnow()
        db.commit()

        user = db.get(User, req.user_id)
        maybe_send_email(user.email, "Leave Rejected",
            f"Your {req.leave_type.value} leave {req.start_date} to {req.end_date} ({req.hours} hours) was rejected.")
        flash("Request rejected.", "info")
    return redirect(url_for("my_requests"))

@app.post("/requests/<int:req_id>/cancel")
@login_required
def cancel_request(req_id):
    with SessionLocal() as db:
        req = db.get(LeaveRequest, req_id)
        if not req or req.user_id != current_user.id:
            flash("Invalid request.", "warning")
            return redirect(url_for("my_requests"))
        if req.status == LeaveStatus.approved:
            bal = db.scalar(select(LeaveBalance).where(LeaveBalance.user_id==req.user_id))
            if req.leave_type.value == "annual":
                bal.annual_hours += req.hours
            else:
                bal.sick_hours += req.hours
        req.status = LeaveStatus.cancelled
        req.decided_at = datetime.utcnow()
        db.commit()
        flash("Request cancelled.", "info")
    return redirect(url_for("my_requests"))

@app.route("/users", methods=["GET","POST"])
@login_required
@role_required("admin")
def manage_users():
    form = UserForm()
    with SessionLocal() as db:
        all_users = db.scalars(select(User).order_by(User.name.asc())).all()
    if form.validate_on_submit():
        with SessionLocal() as db:
            existing = db.scalar(select(User).where(User.email==form.email.data.lower().strip()))
            if existing:
                existing.name = form.name.data.strip()
                from models import Role as R
                existing.role = getattr(R, form.role.data)
                if form.password.data:
                    existing.password_hash = generate_password_hash(form.password.data)
                bal = db.scalar(select(LeaveBalance).where(LeaveBalance.user_id==existing.id))
                if not bal:
                    bal = LeaveBalance(user_id=existing.id, annual_hours=0.0, sick_hours=0.0)
                    db.add(bal)
                bal.annual_hours = float(form.annual_hours.data)
                bal.sick_hours = float(form.sick_hours.data)
                db.commit()
                flash("User updated.", "success")
            else:
                from models import Role as R
                u = User(
                    name=form.name.data.strip(),
                    email=form.email.data.lower().strip(),
                    password_hash=generate_password_hash(form.password.data or "changeme123"),
                    role=getattr(R, form.role.data)
                )
                db.add(u); db.flush()
                db.add(LeaveBalance(user_id=u.id, annual_hours=float(form.annual_hours.data), sick_hours=float(form.sick_hours.data)))
                db.commit()
                flash("User created.", "success")
        return redirect(url_for("manage_users"))
    return render_template("manage_users.html", form=form, users=all_users)

@app.get("/api/events")
@login_required
def api_events():
    with SessionLocal() as db:
        rows = db.scalars(select(LeaveRequest).where(LeaveRequest.status==LeaveStatus.approved)).all()
        # Eager load user names
        events = [{
            "title": f"{db.get(User, r.user_id).name} ({r.leave_type.value} {r.hours}h)",
            "start": r.start_date.isoformat(),
            "end": r.end_date.isoformat(),
            "allDay": True
        } for r in rows]
    return jsonify(events)

@app.get("/calendar")
@login_required
def calendar():
    return render_template("calendar.html")

@app.get("/export/csv")
@login_required
def export_csv():
    from sqlalchemy import select
    with SessionLocal() as db:
        rows = db.scalars(select(LeaveRequest).order_by(LeaveRequest.created_at.desc())).all()
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["ID","Employee","Email","Type","Start","End","Hours","Status","Created","Decided"])
    for r in rows:
        # fetch user for name/email
        emp = None
        with SessionLocal() as db2:
            emp = db2.get(User, r.user_id)
        writer.writerow([
            r.id, emp.name if emp else "", emp.email if emp else "", r.leave_type.value,
            r.start_date.isoformat(), r.end_date.isoformat(), r.hours,
            r.status.value, r.created_at.isoformat(sep=" ", timespec="seconds"),
            r.decided_at.isoformat(sep=" ", timespec="seconds") if r.decided_at else ""
        ])
    mem = io.BytesIO(output.getvalue().encode("utf-8")); mem.seek(0)
    return send_file(mem, mimetype="text/csv", as_attachment=True, download_name="leave_requests.csv")

if __name__ == "__main__":
    app.run(debug=True)
