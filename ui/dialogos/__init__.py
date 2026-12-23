# ui/dialogos/__init__.py
from ui.dialogos.gestionar_usuarios import DialogoGestionarUsuarios
from ui.dialogos.seleccionar_militante import DialogoSeleccionarMilitante
from ui.dialogos.registrar_nucleo import DialogoRegistrarNucleo
from ui.dialogos.importar_exportar import DialogoImportarExportar
from ui.dialogos.recepcion_cotizacion import DialogoRecepcionCotizacion

__all__ = ["DialogoGestionarUsuarios", "DialogoSeleccionarMilitante",
           "DialogoRegistrarNucleo", "DialogoImportarExportar",
           "DialogoRecepcionCotizacion"]
