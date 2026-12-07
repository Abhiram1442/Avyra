"""Entry point for the server: uvicorn backend.main:app"""

from backend.api.app import create_app

app = create_app()