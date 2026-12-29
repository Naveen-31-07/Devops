from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from flask import current_app

from . import db
from .models import BLOCKING, Booking, Setting

try:
    IST = ZoneInfo("Asia/Kolkata")
except ZoneInfoNotFoundError:  # Windows has no timezone database unless tzdata is installed
    IST = timezone(timedelta(hours=5, minutes=30))
SETTING_KEYS = ("hall_name", "tagline", "address", "phone", "capacity", "rules")


def today():
    return datetime.now(IST).date()


def get_settings():
    s = {"hall_name": current_app.config["HALL_NAME"], "tagline": "Weddings, meetings, cultural events and more.",
         "address": "Davanagere, Karnataka", "phone": "", "capacity": "", "rules": ""}
    try:
        s.update({r.key: r.value for r in Setting.query.all() if r.value})
    except Exception:  # tables not created yet
        db.session.rollback()
    return s


def parse_slot(f):
    """Return ((day, start, end, guests), None) or (None, error message)."""
    try:
        day = date.fromisoformat(f.get("day", ""))
        start, end = time.fromisoformat(f.get("start", "")), time.fromisoformat(f.get("end", ""))
        guests = int(f.get("guests") or 0)
    except ValueError:
        return None, "Enter a valid date, time and guest count."
    cap = get_settings()["capacity"]
    if day < today() or day > today() + timedelta(days=730):
        return None, "Choose a date from today up to two years ahead."
    if end <= start:
        return None, "End time must be after the start time (same day)."
    if guests < 0 or (cap.isdigit() and guests > int(cap)):
        return None, f"Guest count must be between 0 and {cap or 'a valid number'}."
    return (day, start, end, guests), None


def clash(day, start, end, skip=None):
    q = Booking.query.filter(Booking.day == day, Booking.status.in_(BLOCKING),
                             Booking.starts_at < end, Booking.ends_at > start)
    if skip:
        q = q.filter(Booking.id != skip)
    return q.first()
