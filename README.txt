Virtual Inventory — Starter Pack

Files:
- schema.sql                    -> DB schema (products, purchases, client_product_settings)
- products.csv                  -> Your product catalog (from the list you sent)
- purchases_sample.csv          -> Example purchases to test
- inventory_api.py              -> FastAPI router with endpoints for products, purchases, and predictions

How to install:
1) Put 'inventory_api.py' into your app folder (e.g., C:\Users\...\jack_app\app\inventory_api.py).
2) In main.py, add:
     from inventory_api import router as inventory_router
     app.include_router(inventory_router, prefix="/api")
3) Start/reload the app. On startup, the schema is ensured automatically.
4) Import products:
   - via API: POST /api/products/import (multipart file) with products.csv
   - or run the SQL in schema.sql (optional) and then POST products.
5) Import purchases:
   - POST /api/purchases/import with purchases_sample.csv (or your real CSV).
   - Or POST /api/purchases one by one.

Test endpoints:
- GET /api/products
- GET /api/purchases?client_id=1
- GET /api/inventory/predictions?days=60&buffer=7

Planner integration (later):
- Use /api/inventory/predictions to add a "Stock risks" view/tab or merge into your Call Planner.

Env:
- Set DB_PATH if your SQLite file has a different name/location (default 'app.db').