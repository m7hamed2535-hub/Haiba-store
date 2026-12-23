"""Production entry point, e.g.  gunicorn -w 2 wsgi:application"""
import os

os.environ.setdefault("HAIBA_SECURE_COOKIES", "1")  # requires HTTPS

from app import create_app  # noqa: E402

application = create_app()
