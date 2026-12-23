"""
core/database.py
Capa de acceso a datos usando sqlite3 puro.
"""
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from config.settings import settings


# Ruta del archivo SQLite
DB_PATH: Path = settings.ruta_bd

# Estados base del militante: (nombre, cuenta_como_activo, es_sistema, orden)
ESTADOS_MILITANTES_BASE = (
    ("Activo", 1, 1, 1),
    ("Proceso de desactivación", 1, 1, 2),
    ("Proceso de separación", 1, 1, 3),
    ("Desactivado", 0, 1, 4),
)


def _conectar() -> sqlite3.Connection:
    """Crea una conexión con configuración óptima."""
    conn = sqlite3.connect(
        str(DB_PATH),
        check_same_thread=False,   # Permitir uso desde el hilo de Tkinter
        timeout=10.0,              # Esperar si hay lock
    )
    conn.row_factory = sqlite3.Row  # Acceso por nombre de columna
    # Activar claves foráneas (SQLite las trae desactivadas por defecto)
    conn.execute("PRAGMA foreign_keys = ON")
    # Modo WAL: mejor concurrencia lectura/escritura
    conn.execute("PRAGMA journal_mode = WAL")
    # Sincronización normal (balance velocidad/seguridad)
    conn.execute("PRAGMA synchronous = NORMAL")
    return conn


@contextmanager
def get_connection() -> Iterator[sqlite3.Connection]:
    """
    Context manager: abre conexión, la cierra al salir.
    Hace commit si no hubo excepción, rollback si falló.
    """
    conn = _conectar()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db() -> None:
    """Crea todas las tablas si no existen."""
    with get_connection() as conn:
        cur = conn.cursor()

        # --- Usuarios ---
        cur.execute("""
            CREATE TABLE IF NOT EXISTS usuarios (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                nombre_completo TEXT NOT NULL,
                password_hash TEXT NOT NULL,
                rol TEXT NOT NULL DEFAULT 'consulta',
                activo INTEGER NOT NULL DEFAULT 1,
                email_corporativo TEXT,
                creado_en TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
                ultimo_login TEXT
            )
        """)

        # --- Estados del militante ---
        cur.execute("""
            CREATE TABLE IF NOT EXISTS estados_militantes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nombre TEXT UNIQUE NOT NULL,
                es_activo INTEGER NOT NULL DEFAULT 1,
                es_sistema INTEGER NOT NULL DEFAULT 0,
                orden INTEGER NOT NULL DEFAULT 0,
                creado_en TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
            )
        """)
        for nombre, es_activo, es_sistema, orden in ESTADOS_MILITANTES_BASE:
            cur.execute(
                """INSERT OR IGNORE INTO estados_militantes
                   (nombre, es_activo, es_sistema, orden)
                   VALUES (?, ?, ?, ?)""",
                (nombre, es_activo, es_sistema, orden),
            )

        # --- Militantes ---
        cur.execute("""
            CREATE TABLE IF NOT EXISTS militantes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ci TEXT UNIQUE NOT NULL,
                nombre TEXT NOT NULL,
                clave_nucleo TEXT NOT NULL,
                activo INTEGER NOT NULL DEFAULT 1,
                estado_id INTEGER REFERENCES estados_militantes(id),
                creado_en TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
            )
        """)
        cur.execute("CREATE INDEX IF NOT EXISTS ix_militantes_ci ON militantes(ci)")
        cur.execute("CREATE INDEX IF NOT EXISTS ix_militantes_nucleo ON militantes(clave_nucleo)")
        cur.execute("CREATE INDEX IF NOT EXISTS ix_militantes_nombre ON militantes(nombre)")

        # --- Pagos ---
        cur.execute("""
            CREATE TABLE IF NOT EXISTS pagos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                uuid TEXT NOT NULL UNIQUE,
                militante_id INTEGER NOT NULL,
                salario_1ra REAL NOT NULL DEFAULT 0,
                desc_1ra REAL NOT NULL DEFAULT 0,
                salario_2da REAL NOT NULL DEFAULT 0,
                desc_2da REAL NOT NULL DEFAULT 0,
                pagado TEXT NOT NULL DEFAULT 'NO',
                forma_pago TEXT,
                codigo_pago TEXT,
                causa_no_cotiza TEXT,
                meses_atrasados TEXT,
                importe_atraso REAL NOT NULL DEFAULT 0,
                importe_diferencia REAL NOT NULL DEFAULT 0,
                importe_devolucion REAL NOT NULL DEFAULT 0,
                importe_donacion REAL NOT NULL DEFAULT 0,
                importe_adelanto REAL NOT NULL DEFAULT 0,
                mes TEXT NOT NULL,
                anio INTEGER NOT NULL,
                fecha_registro TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
                fecha_modificacion TEXT,
                registrado_por INTEGER,
                modificado_por INTEGER,
                requiere_revision INTEGER NOT NULL DEFAULT 0,
                sincronizado INTEGER NOT NULL DEFAULT 0,
                FOREIGN KEY (militante_id) REFERENCES militantes(id) ON DELETE CASCADE,
                FOREIGN KEY (registrado_por) REFERENCES usuarios(id) ON DELETE SET NULL,
                UNIQUE (militante_id, mes, anio)
            )
        """)
        cur.execute("CREATE INDEX IF NOT EXISTS ix_pagos_periodo ON pagos(anio, mes)")
        cur.execute("CREATE INDEX IF NOT EXISTS ix_pagos_sinc ON pagos(sincronizado)")

        # --- Auditoría ---
        cur.execute("""
            CREATE TABLE IF NOT EXISTS auditoria (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                usuario_id INTEGER,
                username TEXT,
                accion TEXT NOT NULL,
                tabla_afectada TEXT,
                registro_id INTEGER,
                registro_uuid TEXT,
                datos_anteriores TEXT,
                datos_nuevos TEXT,
                ip_cliente TEXT,
                fecha_hora TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
            )
        """)
        cur.execute("CREATE INDEX IF NOT EXISTS ix_auditoria_fecha ON auditoria(fecha_hora)")
        cur.execute("CREATE INDEX IF NOT EXISTS ix_auditoria_usuario ON auditoria(usuario_id)")

        # --- Configuración interna de la app ---
        cur.execute("""
            CREATE TABLE IF NOT EXISTS configuracion (
                clave TEXT PRIMARY KEY,
                valor TEXT
            )
        """)

        conn.commit()
        _migrar_esquema()

def _migrar_esquema() -> None:
    """
    Añade columnas y tablas nuevas sin perder datos.
    Idempotente: se puede ejecutar varias veces sin problema.
    """
    with get_connection() as conn:
        # --- Catálogo de estados del militante ---
        conn.execute("""
            CREATE TABLE IF NOT EXISTS estados_militantes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nombre TEXT UNIQUE NOT NULL,
                es_activo INTEGER NOT NULL DEFAULT 1,
                es_sistema INTEGER NOT NULL DEFAULT 0,
                orden INTEGER NOT NULL DEFAULT 0,
                creado_en TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
            )
        """)
        for nombre, es_activo, es_sistema, orden in ESTADOS_MILITANTES_BASE:
            conn.execute(
                """INSERT OR IGNORE INTO estados_militantes
                   (nombre, es_activo, es_sistema, orden)
                   VALUES (?, ?, ?, ?)""",
                (nombre, es_activo, es_sistema, orden),
            )

        # --- Columna estado_id en militantes ---
        cur = conn.execute("PRAGMA table_info(militantes)")
        columnas_mil = {row["name"] for row in cur.fetchall()}
        if "estado_id" not in columnas_mil:
            conn.execute(
                "ALTER TABLE militantes ADD COLUMN estado_id INTEGER "
                "REFERENCES estados_militantes(id)"
            )
            print("[OK] Migracion: columna 'estado_id' anadida a militantes.")

        conn.execute(
            "CREATE INDEX IF NOT EXISTS ix_militantes_estado "
            "ON militantes(estado_id)"
        )

        # Completar el estado de los registros existentes según 'activo'.
        conn.execute("""
            UPDATE militantes
               SET estado_id = (
                   SELECT id FROM estados_militantes
                    WHERE nombre = CASE WHEN militantes.activo = 1
                                        THEN 'Activo' ELSE 'Desactivado' END
               )
             WHERE estado_id IS NULL
        """)
        # Si el estado y el indicador 'activo' no coinciden, manda el estado.
        conn.execute("""
            UPDATE militantes
               SET activo = (
                   SELECT es_activo FROM estados_militantes
                    WHERE id = militantes.estado_id
               )
             WHERE estado_id IS NOT NULL
               AND activo != (
                   SELECT es_activo FROM estados_militantes
                    WHERE id = militantes.estado_id
               )
        """)

        # --- Columnas de conceptos adicionales en pagos ---
        cur = conn.execute("PRAGMA table_info(pagos)")
        columnas_pagos = {row["name"] for row in cur.fetchall()}
        columnas_nuevas_pagos = (
            ("causa_no_cotiza", "TEXT"),
            ("meses_atrasados", "TEXT"),
            ("importe_atraso", "REAL NOT NULL DEFAULT 0"),
            ("importe_diferencia", "REAL NOT NULL DEFAULT 0"),
            ("importe_devolucion", "REAL NOT NULL DEFAULT 0"),
            ("importe_donacion", "REAL NOT NULL DEFAULT 0"),
            ("importe_adelanto", "REAL NOT NULL DEFAULT 0"),
        )
        for nombre, definicion in columnas_nuevas_pagos:
            if nombre not in columnas_pagos:
                conn.execute(
                    f"ALTER TABLE pagos ADD COLUMN {nombre} {definicion}"
                )
                print(
                    f"[OK] Migracion: columna '{nombre}' anadida a pagos."
                )

        # Obtener columnas actuales de 'usuarios'
        cur = conn.execute("PRAGMA table_info(usuarios)")
        columnas = {row["name"] for row in cur.fetchall()}

        # Añadir 'nucleo_dirige' si no existe
        if "nucleo_dirige" not in columnas:
            conn.execute("ALTER TABLE usuarios ADD COLUMN nucleo_dirige TEXT")
            print("[OK] Migracion: columna 'nucleo_dirige' anadida a usuarios.")

        conn.commit()

# ============================================================
# HELPERS
# ============================================================

def fetch_one(sql: str, params: tuple = ()) -> sqlite3.Row | None:
    with get_connection() as conn:
        cur = conn.execute(sql, params)
        return cur.fetchone()


def fetch_all(sql: str, params: tuple = ()) -> list[sqlite3.Row]:
    with get_connection() as conn:
        cur = conn.execute(sql, params)
        return cur.fetchall()


def execute(sql: str, params: tuple = ()) -> int:
    """Ejecuta INSERT/UPDATE/DELETE. Devuelve el lastrowid."""
    with get_connection() as conn:
        cur = conn.execute(sql, params)
        return cur.lastrowid