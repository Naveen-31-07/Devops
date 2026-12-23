import os
import secrets

from flask import Flask, render_template
from flask_login import LoginManager
from flask_sqlalchemy import SQLAlchemy
from flask_wtf.csrf import CSRFError, CSRFProtect
from sqlalchemy import event
from sqlalchemy.engine import Engine

db = SQLAlchemy()
login = LoginManager()
csrf = CSRFProtect()
login.login_view = "auth.login"
login.login_message = "Please log in to continue."


@event.listens_for(Engine, "connect")
def _sqlite_connect(dbapi, _):
    if type(dbapi).__module__.startswith("sqlite3"):
        dbapi.isolation_level = None  # we choose when a transaction begins
        dbapi.execute("PRAGMA foreign_keys=ON")


@event.listens_for(Engine, "begin")
def _sqlite_begin(conn):
    # Take the write lock up front so "check for clash, then insert" is atomic.
    if conn.dialect.name == "sqlite":
        conn.exec_driver_sql("BEGIN IMMEDIATE")


def create_app(overrides=None):
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    app = Flask(__name__, instance_path=os.path.join(root, "instance"))
    app.config.from_object("config.Config")
    os.makedirs(app.instance_path, exist_ok=True)
    app.config["SQLALCHEMY_DATABASE_URI"] = os.environ.get("DATABASE_URL") or (
        "sqlite:///" + os.path.join(app.instance_path, "hall.db"))
    key_file = os.path.join(app.instance_path, "secret.key")
    if not os.environ.get("SECRET_KEY") and not os.path.exists(key_file):
        with open(key_file, "w") as f:
            f.write(secrets.token_hex(32))
    app.secret_key = os.environ.get("SECRET_KEY") or open(key_file).read().strip()
    app.config.update(overrides or {})

    db.init_app(app)
    login.init_app(app)
    csrf.init_app(app)

    from .auth import bp as auth_bp
    from .main import bp as main_bp
    from .manager import bp as manager_bp
    from .services import get_settings
    for b in (main_bp, auth_bp, manager_bp):
        app.register_blueprint(b)

    from . import cli
    cli.register(app)
    with app.app_context():
        db.create_all()

    @app.context_processor
    def inject():
        return {"hall": get_settings()}

    @app.after_request
    def headers(resp):
        resp.headers.update({"X-Content-Type-Options": "nosniff", "X-Frame-Options": "DENY",
                             "Referrer-Policy": "same-origin"})
        return resp

    @app.errorhandler(CSRFError)
    def bad_csrf(e):
        return render_template("error.html", code=400, msg="Your form expired. Go back, refresh and try again."), 400

    @app.errorhandler(404)
    def nf(e):
        return render_template("error.html", code=404, msg="That page does not exist."), 404

    return app
