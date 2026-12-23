"""
cambiar_pwd_admin.py — cambia la contraseña del usuario admin.
Uso: python Scripts/cambiar_pwd_admin.py [nueva_contraseña]
"""
import getpass
import sys
from pathlib import Path

# Añadir la raíz del proyecto al sys.path
RAIZ = Path(__file__).resolve().parent.parent
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

from core.database import init_db
from core.auth import listar_usuarios, cambiar_password

init_db()

admin = next((u for u in listar_usuarios() if u["username"] == "admin"), None)
if not admin:
    print("[!] No existe el usuario 'admin'.")
    raise SystemExit(1)

nueva = sys.argv[1] if len(sys.argv) > 1 else getpass.getpass("Nueva contraseña: ")
ok, msg = cambiar_password(admin["id"], nueva)
print(f"[{'OK' if ok else '!'}] {msg}")
