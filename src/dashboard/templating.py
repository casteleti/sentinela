"""Instancia compartilhada do Jinja2Templates — evita import circular entre
app.py e os routers (ambos importam deste modulo, nao um do outro)."""
from pathlib import Path

from fastapi.templating import Jinja2Templates

TEMPLATES_DIR = Path(__file__).resolve().parent / "templates"
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))
