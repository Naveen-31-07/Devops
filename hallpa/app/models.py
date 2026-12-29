from datetime import datetime, timezone

from flask_login import UserMixin
from werkzeug.security import check_password_hash, generate_password_hash

from . import db, login


def now():
    return datetime.now(timezone.utc).replace(tzinfo=None)


class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)   # stored lower-case
    phone = db.Column(db.String(10), unique=True, nullable=False)    # 10 digits, no +91
    password_hash = db.Column(db.String(256), nullable=False)
    role = db.Column(db.String(10), nullable=False, default="resident")  # resident | manager
    created_at = db.Column(db.DateTime, default=now)

    def set_password(self, p):
        self.password_hash = generate_password_hash(p)

    def check_password(self, p):
        return check_password_hash(self.password_hash, p)

    @property
    def is_manager(self):
        return self.role == "manager"


@login.user_loader
def load_user(uid):
    return db.session.get(User, int(uid))


BLOCKING = ("Approved", "Maintenance")


class Booking(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"))  # empty for walk-ins and maintenance
    event = db.Column(db.String(80), nullable=False)
    day = db.Column(db.Date, nullable=False, index=True)
    starts_at = db.Column(db.Time, nullable=False)
    ends_at = db.Column(db.Time, nullable=False)
    guests = db.Column(db.Integer, nullable=False, default=0)
    contact_name = db.Column(db.String(80), nullable=False, default="")
    contact_phone = db.Column(db.String(15), nullable=False, default="")
    status = db.Column(db.String(12), nullable=False, index=True)  # Pending|Approved|Rejected|Cancelled|Maintenance
    amount = db.Column(db.Integer, nullable=False, default=0)       # rupees, entered by the manager
    payment = db.Column(db.String(10), nullable=False, default="Unpaid")  # Unpaid|Advance|Paid
    created_at = db.Column(db.DateTime, default=now)

    @property
    def span(self):
        return f"{self.starts_at:%H:%M}-{self.ends_at:%H:%M}"


class LoginAttempt(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    ident = db.Column(db.String(120), index=True)
    at = db.Column(db.DateTime, default=now, index=True)


class CaptchaChallenge(db.Model):
    token = db.Column(db.String(40), primary_key=True)
    answer_hash = db.Column(db.String(64), nullable=False)
    expires_at = db.Column(db.DateTime, nullable=False)


class Setting(db.Model):
    key = db.Column(db.String(30), primary_key=True)
    value = db.Column(db.String(400), nullable=False, default="")
