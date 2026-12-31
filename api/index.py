"""Vercel entry point. Static files are served from the Vite dist directory."""
import os
os.environ.setdefault("PHISHLENS_LIVE", "1")
os.environ["PHISHLENS_API_ONLY"] = "1"
from server import app
