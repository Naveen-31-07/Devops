import re
import secrets
from datetime import timedelta
from urllib.parse import urlparse

from flask import Blueprint, Response, current_app, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required, login_user, logout_user
from sqlalchemy.exc import IntegrityError

from . import captcha, db
from .models import LoginAttempt, User, now

bp = Blueprint("auth", __name__)
EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def norm_phone(raw):
    """Same number typed as 98765 43210, +91 9876543210 or 09876543210 gives one value."""
    d = re.sub(r"\D", "", raw or "")
    if len(d) == 12 and d.startswith("91") or len(d) == 11 and d.startswith("0"):
        d = d[-10:]
    return d if len(d) == 10 and d[0] in "6789" else ""


@bp.route("/captcha.png")
def captcha_png():
    return Response(captcha.new_challenge_png(), mimetype="image/png",
                    headers={"Cache-Control": "no-store, max-age=0"})


@bp.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("main.home"))
    f, errors = request.form, []
    if request.method == "POST":
        captcha_ok = captcha.verify(f.get("captcha"))  # checked first, always consumed
        name = " ".join(f.get("name", "").split())
        email = f.get("email", "").strip().lower()
        phone = norm_phone(f.get("phone"))
        pw = f.get("password", "")
        if not captcha_ok:
            errors.append("The captcha was wrong or expired. Type the letters from the new image.")
        if not 2 <= len(name) <= 80:
            errors.append("Enter your full name.")
        if not EMAIL.match(email) or len(email) > 120:
            errors.append("Enter a valid email address.")
        if not phone:
            errors.append("Enter a valid 10-digit Indian mobile number.")
        if not 8 <= len(pw) <= 128:
            errors.append("Password must be 8 to 128 characters.")
        elif pw != f.get("confirm"):
            errors.append("The two passwords do not match.")
        if not errors:
            if User.query.filter_by(email=email).first():
                errors.append("This email address is already registered.")
            if User.query.filter_by(phone=phone).first():
                errors.append("This phone number is already registered.")
        if not errors:
            user = User(name=name, email=email, phone=phone)
            user.set_password(pw)
            db.session.add(user)
            try:
                db.session.commit()  # database UNIQUE constraints are the final guard against duplicates
            except IntegrityError:
                db.session.rollback()
                errors.append("An account with this email or phone number already exists.")
            else:
                flash("Account created. You can log in now.", "ok")
                return redirect(url_for("auth.login"))
    return render_template("auth/register.html", errors=errors, f=f, nonce=secrets.token_hex(4))


def _safe_next(target):
    p = urlparse(target or "")
    return target if target and not p.netloc and target.startswith("/") and not target.startswith("//") else None


@bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("main.home"))
    error = None
    if request.method == "POST":
        ident = request.form.get("identifier", "").strip().lower()
        key = ident if "@" in ident else (norm_phone(ident) or ident)
        cfg = current_app.config
        recent = LoginAttempt.query.filter(LoginAttempt.ident == key,
                                           LoginAttempt.at > now() - timedelta(minutes=cfg["LOGIN_WINDOW_MIN"])).count()
        if recent >= cfg["LOGIN_MAX_FAILS"]:
            error = f"Too many failed attempts. Try again in {cfg['LOGIN_WINDOW_MIN']} minutes."
        else:
            user = User.query.filter((User.email == key) | (User.phone == key)).first()
            if user and user.check_password(request.form.get("password", "")):
                LoginAttempt.query.filter_by(ident=key).delete()
                db.session.commit()
                login_user(user)
                return redirect(_safe_next(request.args.get("next")) or url_for("main.home"))
            db.session.add(LoginAttempt(ident=key))
            db.session.commit()
            error = "Wrong email, phone number or password."
    return render_template("auth/login.html", error=error)


@bp.post("/logout")
@login_required
def logout():
    logout_user()
    return redirect(url_for("main.home"))
