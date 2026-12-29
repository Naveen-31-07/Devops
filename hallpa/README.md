# Community Hall Booking (Flask) - PythonAnywhere ready

```
wsgi.py            entry point (exposes `app` and `application`)
config.py          settings (hall name, limits)
requirements.txt
app/               __init__ (factory) · models · auth (register/login/captcha) · main (residents)
                   manager (owner only) · services · captcha · cli · templates/ · static/
instance/          created automatically: hall.db (your data) and secret.key. BACK THIS UP.
```

## Run on your computer first
    python -m venv venv
    .\venv\Scripts\python.exe -m pip install -r requirements.txt
    .\venv\Scripts\python.exe -m flask --app wsgi create-manager
    .\venv\Scripts\python.exe -m flask --app wsgi run
(Linux/macOS: `venv/bin/python` instead.) Open http://127.0.0.1:5000

## Publish on PythonAnywhere
1. Create an account at pythonanywhere.com. Go to **Files**, upload `community-hall-pa.zip` to your home folder.
2. Open a **Bash console**: `unzip community-hall-pa.zip` (creates `hallpa`).
3. In the console: `mkvirtualenv hall --python=python3.10` then `cd ~/hallpa && pip install -r requirements.txt`
   (use any Python 3.9+ that PythonAnywhere offers).
4. Create the owner account, once: `cd ~/hallpa && flask --app wsgi create-manager`
5. **Web** tab -> *Add a new web app* -> *Manual configuration* -> the same Python version.
6. On the Web tab set: Source code `/home/YOURNAME/hallpa`, Working directory `/home/YOURNAME/hallpa`,
   Virtualenv `/home/YOURNAME/.virtualenvs/hall`, and a **Static files** entry: URL `/static/` -> `/home/YOURNAME/hallpa/app/static`.
7. Open the **WSGI configuration file** link, delete everything, paste:
```python
import sys, os
sys.path.insert(0, "/home/YOURNAME/hallpa")
os.environ["PRODUCTION"] = "1"            # HTTPS-only cookies
os.environ["HALL_NAME"] = "Your Hall Name"
from wsgi import app as application
```
8. Click **Reload**. Visit `https://YOURNAME.pythonanywhere.com`, log in as manager, open **Manager -> Hall details**.

Notes: after changing code, click Reload. Do not set SECRET_KEY unless you want to; one is generated in `instance/`.
Free accounts need the "extend" button on the Web tab clicked periodically, and cannot use a custom domain.
Use SQLite (default): it makes the double-booking check atomic. Copy `instance/hall.db` regularly as a backup.
