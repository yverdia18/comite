"""
recrear_admin.py — crea el usuario admin si no existe.
Ejecutar desde cualquier carpeta: python Scripts/recrear_admin.py
"""
import sys
from pathlib import Path

# Añadir la raíz del proyecto al sys.path
RAIZ = Path(__file__).resolve().parent.parent
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

from core.database import init_db
from core.auth import listar_usuarios, crear_usuario
from core.roles import ADMIN

init_db()

usuarios = listar_usuarios()
print(f"Usuarios actuales: {len(usuarios)}")

if usuarios:
    print("Ya existen usuarios:")
    for u in usuarios:
        print(f"  - {u['username']} ({u['rol']}) activo={u['activo']}")
else:
    print("[*] Creando usuario admin por defecto...")
    ok, msg = crear_usuario(
        username="admin",
        nombre_completo="Administrador",
        password="ASDasd11",
        rol=ADMIN,
    )
    print(f"[{'OK' if ok else '!'}] {msg}")
    if ok:
        print("[OK] Login: admin / ASDasd11 (cambie la contraseña)")
