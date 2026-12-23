"""
inspeccionar_bd.py
Muestra el estado de la base de datos SQLite (solo lectura).
Ejecutar desde cualquier carpeta: python Scripts/inspeccionar_bd.py
"""
import sqlite3
import sys
from pathlib import Path

# Añadir la raíz del proyecto al sys.path
RAIZ = Path(__file__).resolve().parent.parent
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

from config.settings import settings

db_path = settings.ruta_bd

print("=" * 60)
print("INSPECCION DE LA BASE DE DATOS")
print("=" * 60)
print(f"Archivo: {db_path}")
print(f"Existe:  {db_path.exists()}")
print()

if not db_path.exists():
    raise SystemExit("La BD no existe. Ejecute main.py primero.")

# Conexión de solo lectura (no crea ni modifica nada)
con = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
con.row_factory = sqlite3.Row

tablas = [r["name"] for r in con.execute(
    "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
)]
print("Tablas:")
for t in tablas:
    n = con.execute(f"SELECT COUNT(*) AS n FROM {t}").fetchone()["n"]
    print(f"  - {t}: {n} fila(s)")
print()

print("Usuarios:")
for u in con.execute(
    "SELECT id, username, nombre_completo, rol, activo, nucleo_dirige "
    "FROM usuarios ORDER BY username"
):
    extra = f" | nucleo={u['nucleo_dirige']}" if u["nucleo_dirige"] else ""
    print(f"  - {u['username']} | {u['nombre_completo']} | "
          f"{u['rol']} | activo={u['activo']}{extra}")
print()

print("Militantes por nucleo:")
for r in con.execute(
    "SELECT clave_nucleo, COUNT(*) AS n FROM militantes "
    "WHERE activo = 1 GROUP BY clave_nucleo ORDER BY clave_nucleo"
):
    print(f"  - {r['clave_nucleo']}: {r['n']}")
print()

print("Pagos:")
pagos = con.execute(
    "SELECT COUNT(*) AS n, "
    "COALESCE(SUM(CASE WHEN pagado='SI' THEN 1 ELSE 0 END), 0) AS pagados "
    "FROM pagos"
).fetchone()
print(f"  - Registros: {pagos['n']}")
print(f"  - Pagados:   {pagos['pagados']}")
print()

print("Últimos movimientos de auditoría:")
for r in con.execute(
    "SELECT fecha_hora, username, accion, tabla_afectada "
    "FROM auditoria ORDER BY id DESC LIMIT 10"
):
    print(f"  - {r['fecha_hora']} | {r['username'] or '-'} | "
          f"{r['accion']} | {r['tabla_afectada'] or '-'}")
print()

print("Integridad:", con.execute("PRAGMA integrity_check").fetchone()[0])
con.close()
