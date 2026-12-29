import click

from . import db
from .models import User


def register(app):
    @app.cli.command("create-manager")
    @click.option("--name", prompt=True)
    @click.option("--email", prompt=True)
    @click.option("--phone", prompt=True)
    @click.password_option()
    def create_manager(name, email, phone, password):
        """Create the one manager account (the hall owner). Run once on the server."""
        from .auth import norm_phone
        if User.query.filter_by(role="manager").first():
            raise click.ClickException("A manager already exists. There can only be one.")
        phone = norm_phone(phone)
        if not phone or len(password) < 8:
            raise click.ClickException("Use a valid 10-digit mobile number and a password of 8+ characters.")
        u = User(name=name.strip(), email=email.strip().lower(), phone=phone, role="manager")
        u.set_password(password)
        db.session.add(u)
        db.session.commit()
        click.echo("Manager created. Log in at /login.")
