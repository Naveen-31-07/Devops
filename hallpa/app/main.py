import calendar
from datetime import date, timedelta

from flask import Blueprint, abort, current_app, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from . import db
from .models import BLOCKING, Booking
from .services import clash, parse_slot, today

bp = Blueprint("main", __name__)


@bp.route("/")
def home():
    try:
        y, m = map(int, request.args.get("month", "").split("-"))
        first = date(y, m, 1)
    except ValueError:
        first = today().replace(day=1)
    nxt = (first.replace(day=28) + timedelta(days=4)).replace(day=1)
    busy = {}
    for b in Booking.query.filter(Booking.day >= first, Booking.day < nxt, Booking.status.in_(BLOCKING)) \
            .order_by(Booking.starts_at):
        busy.setdefault(b.day, []).append(b)  # residents see times only, never who booked
    upcoming = Booking.query.filter(Booking.status == "Approved", Booking.day >= today()).count()
    return render_template("home.html", upcoming=upcoming, first=first, busy=busy, today=today(), nxt=nxt,
                           prev=(first - timedelta(days=1)).replace(day=1),
                           weeks=calendar.Calendar(0).monthdatescalendar(first.year, first.month))


@bp.post("/book")
@login_required
def book():
    slot, err = parse_slot(request.form)
    event = " ".join(request.form.get("event", "").split())[:80]
    pending = Booking.query.filter_by(user_id=current_user.id, status="Pending").count()
    if not err and not event:
        err = "Enter the type of event."
    elif not err and pending >= current_app.config["MAX_PENDING"]:
        err = "You already have too many requests waiting. Wait for the manager to respond."
    elif not err and clash(*slot[:3]):
        err = "That time overlaps an existing booking or maintenance."
    if err:
        flash(err, "err")
    else:
        day, start, end, guests = slot
        db.session.add(Booking(user_id=current_user.id, event=event, day=day, starts_at=start, ends_at=end,
                               guests=guests, contact_name=current_user.name, contact_phone=current_user.phone,
                               status="Pending"))
        db.session.commit()
        flash("Request sent. The manager will review it.", "ok")
    return redirect(url_for("main.my_bookings" if not err else "main.home"))


@bp.route("/my-bookings")
@login_required
def my_bookings():
    rows = Booking.query.filter_by(user_id=current_user.id).order_by(Booking.day.desc(), Booking.starts_at).all()
    return render_template("my_bookings.html", rows=rows, today=today())


@bp.post("/my-bookings/<int:bid>/cancel")
@login_required
def cancel(bid):
    b = db.session.get(Booking, bid)
    if not b or b.user_id != current_user.id:
        abort(404)
    if b.status in ("Pending", "Approved") and b.day >= today():
        b.status = "Cancelled"
        db.session.commit()
        flash("Booking cancelled.", "ok")
    return redirect(url_for("main.my_bookings"))
