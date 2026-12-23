# ui/widgets/__init__.py
from ui.widgets.tooltip import ToolTip
from ui.widgets.entries import (
    EntryConPlaceholder,
    EntryDeshabilitadoConPlaceholder,
    EntryCodigoTransferencia,
)
from ui.widgets.combobox import ComboboxCondicional
from ui.widgets.tabla import configurar_estilo_treeview, TablaScroll

__all__ = [
    "ToolTip",
    "EntryConPlaceholder",
    "EntryDeshabilitadoConPlaceholder",
    "EntryCodigoTransferencia",
    "ComboboxCondicional",
    "configurar_estilo_treeview",
    "TablaScroll",
]