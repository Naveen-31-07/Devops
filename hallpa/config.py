import os
from datetime import timedelta


class Config:
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = os.environ.get("PRODUCTION") == "1"  # HTTPS only when deployed
    PERMANENT_SESSION_LIFETIME = timedelta(days=7)
    HALL_NAME = os.environ.get("HALL_NAME", "Davanagere Community Hall")
    MAX_PENDING = 5          # open requests one resident may have
    CAPTCHA_TTL = 300        # seconds a captcha stays valid
    LOGIN_MAX_FAILS = 5      # failed logins allowed ...
    LOGIN_WINDOW_MIN = 15    # ... within this many minutes
