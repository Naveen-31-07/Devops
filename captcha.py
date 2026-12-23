"""Self-hosted image captcha. No external service, so it works on PythonAnywhere free accounts.
Answers live on the server and are deleted on first use, so a solved captcha cannot be replayed."""
import hmac, io, random, secrets
from datetime import timedelta
from hashlib import sha256

from flask import current_app, session
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from . import db
from .models import CaptchaChallenge, now

ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # no 0/O/1/I


def _answer():
    return "".join(secrets.choice(ALPHABET) for _ in range(5))


def _hash(text):
    return hmac.new(current_app.secret_key.encode(), text.strip().upper().encode(), sha256).hexdigest()


def _font(size):
    for path in ("DejaVuSans-Bold.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"):
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            pass
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


def new_challenge_png():
    CaptchaChallenge.query.filter(CaptchaChallenge.expires_at < now()).delete()
    answer, token = _answer(), secrets.token_urlsafe(24)
    db.session.add(CaptchaChallenge(token=token, answer_hash=_hash(answer),
                                    expires_at=now() + timedelta(seconds=current_app.config["CAPTCHA_TTL"])))
    db.session.commit()
    session["cap"] = token
    rnd = random.Random()
    img = Image.new("RGB", (190, 64), (245, 242, 255))
    d = ImageDraw.Draw(img)
    for _ in range(7):
        d.line([(rnd.randint(0, 190), rnd.randint(0, 64)), (rnd.randint(0, 190), rnd.randint(0, 64))],
               fill=(rnd.randint(120, 200),) * 3, width=2)
    for i, ch in enumerate(answer):
        tile = Image.new("RGBA", (46, 58), (0, 0, 0, 0))
        ImageDraw.Draw(tile).text((8, 6), ch, font=_font(34),
                                  fill=(rnd.randint(20, 90), rnd.randint(20, 60), rnd.randint(80, 160), 255))
        tile = tile.rotate(rnd.uniform(-22, 22), resample=Image.BICUBIC, expand=True)
        img.paste(tile, (8 + i * 35, rnd.randint(0, 6)), tile)
    for _ in range(120):
        d.point((rnd.randint(0, 189), rnd.randint(0, 63)), fill=(rnd.randint(90, 180),) * 3)
    out = io.BytesIO()
    img.filter(ImageFilter.SMOOTH).save(out, "PNG")
    return out.getvalue()


def verify(text):
    """Single use: the challenge is deleted whether or not the answer is right."""
    token = session.pop("cap", None)
    row = db.session.get(CaptchaChallenge, token) if token else None
    if not row:
        return False
    ok = row.expires_at > now() and hmac.compare_digest(row.answer_hash, _hash(text or ""))
    db.session.delete(row)
    db.session.commit()
    return ok
