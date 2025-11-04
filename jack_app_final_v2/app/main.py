
from fastapi import FastAPI, Request, Form
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from starlette.templating import Jinja2Templates
from starlette.middleware.sessions import SessionMiddleware
import sqlite3

app = FastAPI()
app.add_middleware(SessionMiddleware, secret_key='your-secret-key')

app.mount("/static", StaticFiles(directory="app/static"), name="static")
templates = Jinja2Templates(directory="app/templates")

def get_db_connection():
    conn = sqlite3.connect("clients.db")
    conn.row_factory = sqlite3.Row
    return conn

@app.get("/index")
def read_index(request: Request):
    conn = get_db_connection()
    clients = conn.execute("SELECT * FROM clients").fetchall()
    conn.close()
    return templates.TemplateResponse("index.html", {"request": request, "clients": clients})
