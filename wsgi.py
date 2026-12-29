"""WSGI giriş noktası (PythonAnywhere, gunicorn, waitress)."""
from yaslidestek import create_app

application = app = create_app()
