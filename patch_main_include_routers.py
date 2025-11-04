
# patch_main_include_routers.py
import os, re, sys, time, shutil

MAIN_PATH = os.path.abspath(os.path.join(os.path.dirname(__file__), "main.py"))

BLOCK = """
# --- Routers: AI + Orders (auto-inserted) ---
try:
    from routers import ai as ai_router
    from routers import orders as orders_router
except ImportError:
    from app.routers import ai as ai_router
    from app.routers import orders as orders_router

app.include_router(ai_router.router, prefix="/api")
app.include_router(orders_router.router, prefix="/api")
# --- end auto-inserted ---
""".strip("\\n")

def already_has_block(text: str) -> bool:
    return ("from routers import ai as ai_router" in text or
            "from app.routers import ai as ai_router" in text) and \
           ("include_router(ai_router.router" in text) and \
           ("include_router(orders_router.router" in text)

def insert_after_app_creation(text: str, block: str) -> str:
    # find line where app = FastAPI( ... )
    pattern = re.compile(r"^\\s*app\\s*=\\s*FastAPI\\s*\\(.*?\\)\\s*$", re.MULTILINE)
    m = pattern.search(text)
    if not m:
        # try to find 'app = FastAPI' without parentheses on same line
        pattern2 = re.compile(r"^\\s*app\\s*=\\s*FastAPI\\b.*$", re.MULTILINE)
        m = pattern2.search(text)
    if not m:
        raise SystemExit("ERRO: não encontrei a linha 'app = FastAPI(...)' em main.py — ajuste manual.")
    insert_pos = m.end()
    return text[:insert_pos] + "\\n\\n" + block + "\\n" + text[insert_pos:]

def main():
    if not os.path.exists(MAIN_PATH):
        raise SystemExit(f"ERRO: main.py não encontrado em {MAIN_PATH}")

    with open(MAIN_PATH, "r", encoding="utf-8") as f:
        original = f.read()

    if already_has_block(original):
        print("Nada a fazer: routers já incluídos.")
        return

    updated = insert_after_app_creation(original, BLOCK)

    backup_path = MAIN_PATH + f".backup.{time.strftime('%Y%m%d-%H%M%S')}.py"
    shutil.copyfile(MAIN_PATH, backup_path)

    with open(MAIN_PATH, "w", encoding="utf-8") as f:
        f.write(updated)

    print("OK: routers incluídos no main.py")
    print("Backup criado em:", backup_path)

if __name__ == "__main__":
    main()
