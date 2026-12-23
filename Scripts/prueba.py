"""
prueba.py — prueba rápida de conexión y lectura de la base de datos.
Ejecutar desde cualquier carpeta: python Scripts/prueba.py
"""
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

from core.database import init_db, fetch_one, fetch_all

init_db()

print("Conexión a la BD: OK")
print("Usuarios:", fetch_one("SELECT COUNT(*) AS n FROM usuarios")["n"])
print("Militantes:", fetch_one("SELECT COUNT(*) AS n FROM militantes")["n"])
print("Pagos:", fetch_one("SELECT COUNT(*) AS n FROM pagos")["n"])

nucleos = fetch_all(
    "SELECT DISTINCT clave_nucleo FROM militantes WHERE activo = 1 "
    "ORDER BY clave_nucleo"
)
print("Núcleos:", [n["clave_nucleo"] for n in nucleos])
