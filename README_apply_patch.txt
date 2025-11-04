# Como usar o patch (adicionar /api/ai e /api/orders no main.py)

1) Copie **patch_main_include_routers.py** para a pasta do seu app (onde está o `main.py`):
   Ex.: `C:\Users\stati\Desktop\jack_app\app\patch_main_include_routers.py`

2) No CMD dessa pasta, rode:
   ```bat
   python patch_main_include_routers.py
   ```

   - O script faz um **backup automático** do seu `main.py` e insere o bloco:
     ```python
     try:
         from routers import ai as ai_router
         from routers import orders as orders_router
     except ImportError:
         from app.routers import ai as ai_router
         from app.routers import orders as orders_router

     app.include_router(ai_router.router, prefix="/api")
     app.include_router(orders_router.router, prefix="/api")
     ```

3) Reinicie o servidor:
   ```bat
   uvicorn main:app --reload
   ```

4) Verifique as rotas:
   ```bat
   python -c "from fastapi.routing import APIRoute; from main import app; print([r.path for r in app.routes if isinstance(r, APIRoute)])"
   ```

5) Teste:
   - Preview: `GET http://127.0.0.1:8000/api/ai/ttb/preview?client_id=1&db_path=./clients.db`
   - Reindex: `POST http://127.0.0.1:8000/api/ai/ttb/reindex?db_path=./clients.db`
