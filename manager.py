import csv
import io
from datetime import timedelta
from functools import wraps

from flask import Blueprint, Response, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user

from . import db
from .models import Booking, Setting, User
from .services import SETTING_KEYS, clash, get_settings, parse_slot, today

bp = Blueprint("manager", __name__, url_prefix="/manager")
PAYMENTS = ("Unpaid", "Advance", "Paid")


def manager_required(view):
    @wraps(view)
    def inner(*a, **k):
        if not current_user.is_authenticated:
            return redirect(url_for("auth.login", next=request.path))
        if not current_user.is_manager:
            abort(404)  # everyone else sees a plain "not found"
        return view(*a, **k)
    return inner


def _rupees(raw):
    return int(raw) if (raw or "").isdigit() and int(raw) < 10**8 else 0


def _create(status):
    f = request.form
    slot, err = parse_slot(f)
    event = " ".join(f.get("event", "").split())[:80]
    if not err and not event:
        err = "Enter the event or the work being done."
    elif not err and clash(*slot[:3]):
        err = "That time overlaps an existing booking or maintenance."
    if err:
        flash(err, "err")
        return
    day, start, end, guests = slot
    name = " ".join(f.get("name", "").split())[:80] or "Manager"
    db.session.add(Booking(event=event, day=day, starts_at=start, ends_at=end, guests=guests, status=status,
                           contact_name=name, contact_phone=f.get("phone", "").strip()[:15],
                           amount=_rupees(f.get("amount")),
                           payment=f.get("payment") if f.get("payment") in PAYMENTS else "Unpaid"))
    db.session.commit()
    flash("Saved.", "ok")


@bp.route("/")
@manager_required
def dashboard():
    t = today()
    q = Booking.query
    stats = {"pending": q.filter_by(status="Pending").count(),
             "upcoming": q.filter(Booking.status == "Approved", Booking.day >= t).count(),
             "month": q.filter(Booking.status == "Approved", Booking.day >= t.replace(day=1),
                               Booking.day < (t.replace(day=28) + timedelta(days=4)).replace(day=1)).count(),
             "residents": User.query.filter_by(role="resident").count()}
    pending = q.filter_by(status="Pending").order_by(Booking.day, Booking.starts_at).all()
    upcoming = q.filter(Booking.status.in_(("Approved", "Maintenance")), Booking.day >= t) \
        .order_by(Booking.day, Booking.starts_at).limit(10).all()
    return render_template("manager/dashboard.html", stats=stats, pending=pending, upcoming=upcoming, today=t)


@bp.post("/maintenance")
@manager_required
def maintenance():
    _create("Maintenance")
    return redirect(url_for("manager.dashboard"))


@bp.post("/walk-in")
@manager_required
def walk_in():
    _create("Approved")
    return redirect(url_for("manager.dashboard"))


@bp.post("/booking/<int:bid>/<any(approve,reject,cancel):action>")
@manager_required
def decide(bid, action):
    b = db.session.get(Booking, bid)
    if not b:
        abort(404)
    if action == "approve":
        if b.status != "Pending" or clash(b.day, b.starts_at, b.ends_at, skip=b.id):
            flash("Cannot approve: it is not pending, or the slot is already taken.", "err")
        else:
            b.status = "Approved"
    elif action == "reject" and b.status == "Pending":
        b.status = "Rejected"
    elif action == "cancel" and b.status in ("Approved", "Maintenance", "Pending"):
        b.status = "Cancelled"
    db.session.commit()
    return redirect(request.referrer or url_for("manager.dashboard"))


@bp.post("/booking/<int:bid>/payment")
@manager_required
def payment(bid):
    b = db.session.get(Booking, bid) or abort(404)
    b.amount = _rupees(request.form.get("amount"))
    b.payment = request.form.get("payment") if request.form.get("payment") in PAYMENTS else b.payment
    db.session.commit()
    return redirect(request.referrer or url_for("manager.records"))


def _search():
    q, status = request.args.get("q", "").strip(), request.args.get("status", "")
    query = Booking.query
    if status:
        query = query.filter(Booking.status == status)
    if q:
        like = f"%{q}%"
        query = query.filter(Booking.contact_name.ilike(like) | Booking.event.ilike(like)
                             | Booking.contact_phone.ilike(like) | db.cast(Booking.day, db.String).like(like))
    return query.order_by(Booking.day.desc(), Booking.starts_at)


@bp.route("/records")
@manager_required
def records():
    page = _search().paginate(page=request.args.get("page", 1, type=int), per_page=25, error_out=False)
    return render_template("manager/records.html", page=page, payments=PAYMENTS)


@bp.route("/export.csv")
@manager_required
def export():
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(["id", "name", "phone", "event", "date", "from", "to", "guests", "status", "amount", "payment"])
    safe = lambda v: "'" + v if isinstance(v, str) and v[:1] in "=+-@" else v  # blocks spreadsheet formulas
    for b in _search():
        w.writerow([safe(v) for v in (b.id, b.contact_name, b.contact_phone, b.event, b.day, f"{b.starts_at:%H:%M}",
                                      f"{b.ends_at:%H:%M}", b.guests, b.status, b.amount, b.payment)])
    return Response(out.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition": "attachment; filename=hall-bookings.csv"})


@bp.route("/settings", methods=["GET", "POST"])
@manager_required
def settings():
    if request.method == "POST":
        for key in SETTING_KEYS:
            val = request.form.get(key, "").strip()[:400]
            if key == "capacity" and val and not val.isdigit():
                flash("Capacity must be a number.", "err")
                return redirect(url_for("manager.settings"))
            row = db.session.get(Setting, key) or Setting(key=key)
            row.value = val
            db.session.add(row)
        db.session.commit()
        flash("Hall details saved.", "ok")
        return redirect(url_for("manager.settings"))
    return render_template("manager/settings.html", s=get_settings())
