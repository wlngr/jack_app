# api_addon_routes.py
from fastapi.responses import JSONResponse
from fastapi import HTTPException

def register_api_addon(app):
    import db

    @app.get("/api/client/{client_id}")
    async def api_client(client_id: int):
        c = db.get_client(client_id)
        if not c:
            raise HTTPException(status_code=404, detail="Client not found")
        return JSONResponse(c)

    @app.get("/api/notes")
    async def api_notes(client_id: int):
        try:
            notes = db.list_notes(client_id)
        except Exception:
            notes = []
        return JSONResponse(notes)
