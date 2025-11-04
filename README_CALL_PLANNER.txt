CALL PLANNER (independente do Sales Manager)

Como instalar:
1) Execute a migração no seu SQLite:
   sqlite3 clients.db < migrations/003_call_planner.sql

2) Inclua o router no FastAPI (main.py):
   from call_planner import router as call_planner_router
   app.include_router(call_planner_router, prefix="/calls", tags=["Call Planner"])

3) Testes rápidos:
   - Criar
     curl -X POST "http://127.0.0.1:8000/calls" -H "Content-Type: application/json" -d      "{"client_id":1,"title":"Follow up","priority":"high","due_at":"2025-10-06T14:30:00","recurrence":"weekly","duration_minutes":20}"
   - Listar
     curl "http://127.0.0.1:8000/calls?status=scheduled"
   - Outcome
     curl -X POST "http://127.0.0.1:8000/calls/1/outcomes" -H "Content-Type: application/json" -d "{"outcome":"completed","outcome_notes":"Fechou pedido"}"
   - Status
     curl -X POST "http://127.0.0.1:8000/calls/1/status/done"

Notas:
- Não altera estruturas existentes; apenas referencia clients.id.
- Reagendamento automático quando outcome = completed e houver recorrência.
- Se seu DB estiver em outro caminho, ajuste em call_planner.py (DB_PATH).