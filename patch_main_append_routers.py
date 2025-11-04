
# patch_main_append_routers.py
import os, sys, time, shutil

MAIN_PATH = os.path.abspath(os.path.join(os.path.dirname(__file__), "main.py"))

BLOCK = """
# --- Routers: AI + Orders (auto-appended) ---
try:
    from routers import ai as ai_router
    from routers import orders as orders_router
except ImportError:
    from app.routers import ai as ai_router
    from app.routers import orders as orders_router

try:
    app.include_router(ai_router.router, prefix="/api")
    app.include_router(orders_router.router, prefix="/api")
except NameError as e:
    # 'app' não existe neste escopo ainda
    raise SystemExit("ERRO: variável 'app' não encontrada. Certifique-se que 'app = FastAPI(...)' está definido antes deste bloco.") from e
# --- end auto-appended ---
""".strip("\n")

def already_has(text: str) -> bool:
    return "include_router(ai_router.router" in text and "include_router(orders_router.router" in text

def main():
    if not os.path.exists(MAIN_PATH):
        raise SystemExit(f"ERRO: main.py não encontrado em {MAIN_PATH}")

    with open(MAIN_PATH, "r", encoding="utf-8") as f:
        original = f.read()

    if already_has(original):
        print("Nada a fazer: routers já incluídos.")
        return

    backup = MAIN_PATH + f".backup.{time.strftime('%Y%m%d-%H%M%S')}.py"
    shutil.copyfile(MAIN_PATH, backup)

    with open(MAIN_PATH, "a", encoding="utf-8") as f:
        f.write("\n\n" + BLOCK + "\n")

    print("OK: routers incluídos (append) no final do main.py")
    print("Backup criado em:", backup)

if __name__ == "__main__":
    main()
