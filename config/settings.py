"""
config/settings.py
Configuración leída desde config.ini.
"""
import configparser
from pathlib import Path

# Ruta raíz del proyecto
BASE_DIR = Path(__file__).resolve().parent.parent
CONFIG_FILE = BASE_DIR / "config.ini"


class Settings:
    def __init__(self, ruta_config: Path = CONFIG_FILE):
        if not ruta_config.exists():
            raise FileNotFoundError(
                f"No se encontró el archivo de configuración: {ruta_config}"
            )

        self.parser = configparser.ConfigParser()
        self.parser.read(ruta_config, encoding="utf-8")

        # --- App ---
        self.app_nombre = self.parser.get("app", "nombre", fallback="Registro Contable PCC")
        self.app_subtitulo = self.parser.get("app", "subtitulo", fallback="")
        self.app_version = self.parser.get("app", "version", fallback="1.0.0")

        # --- Base de datos local ---
        self.sqlite_archivo = self.parser.get("database", "sqlite_archivo", fallback="pcc_finanzas.db")

        # --- Paginación ---
        self.registros_por_pagina = self.parser.getint("paginacion", "registros_por_pagina", fallback=100)

        # --- Sesión ---
        self.timeout_minutos = self.parser.getint("session", "timeout_minutos", fallback=30)

        # --- Correo / coordinación ---
        self.coordinador_email = self.parser.get("coordinacion", "coordinador_email", fallback="")
        self.carpeta_exportaciones = self.parser.get("coordinacion", "carpeta_exportaciones", fallback="exportaciones")
        self.carpeta_importaciones = self.parser.get("coordinacion", "carpeta_importaciones", fallback="importaciones")

    @property
    def ruta_bd(self) -> Path:
        """Ruta absoluta del archivo SQLite."""
        return (BASE_DIR / self.sqlite_archivo).resolve()

    @property
    def ruta_exportaciones(self) -> Path:
        p = (BASE_DIR / self.carpeta_exportaciones).resolve()
        p.mkdir(parents=True, exist_ok=True)
        return p

    @property
    def ruta_importaciones(self) -> Path:
        p = (BASE_DIR / self.carpeta_importaciones).resolve()
        p.mkdir(parents=True, exist_ok=True)
        return p


# Instancia global
settings = Settings()