import os
import time
from sqlalchemy.exc import OperationalError
from waitress import serve
from app import create_app, db

app = create_app()
# Initial schema for a fresh demo deployment only; use migrations for future changes.
with app.app_context():
    for attempt in range(30):
        try:
            db.create_all()
            break
        except OperationalError:
            if attempt == 29:
                raise
            time.sleep(2)
if app.config["CAMPUS_MODE"] != "cloud":
    raise RuntimeError("The cloud container requires CAMPUS_MODE=cloud and an HTTPS-only edge.")
# The platform HTTPS edge terminates TLS. Do not trust arbitrary forwarded headers.
serve(app, host="0.0.0.0", port=int(os.environ.get("PORT", "8000")), url_scheme="https")
