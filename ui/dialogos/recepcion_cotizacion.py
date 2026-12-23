"""
ui/dialogos/recepcion_cotizacion.py
Recepción simplificada de la cotización mensual de un núcleo.

El secretario de comité selecciona el núcleo y el período, captura el
ingreso de cada militante y el sistema calcula la cuota y registra la
forma de pago.
"""
from datetime import datetime

import customtkinter as ctk
from tkinter import messagebox

from core.business_logic import (
    FORMAS_PAGO,
    calcular_cuota_redondeada,
    guardar_pago,
    listar_anios_pago,
    listar_militantes,
    listar_nucleos,
    obtener_pago,
)
from core.roles import SECRETARIO_NUCLEO
from core.utils import (
    MESES,
    formatear_moneda,
    formatear_numero,
    parsear_numero,
)
from ui.estilos import Colores, Fuentes, Dim
from ui.widgets.tabla import configurar_estilo_treeview, TablaScroll


def _neto_pago(pago: dict) -> float:
    return round(
        float(pago.get("salario_1ra") or 0)
        + float(pago.get("salario_2da") or 0)
        - float(pago.get("desc_1ra") or 0)
        - float(pago.get("desc_2da") or 0),
        2,
    )


class DialogoRecepcionCotizacion(ctk.CTkToplevel):
    """Captura simplificada del ingreso y la forma de pago por militante."""

    def __init__(self, master, usuario: dict,
                 nucleo_forzado: str | None = None):
        super().__init__(master)
        self.usuario = usuario or {}
        self.nucleo_forzado = (nucleo_forzado or "").strip() or None
        self.resultado = {"guardados": 0, "errores": []}
        self._filas: dict[str, dict] = {}
        self._filtro_actual = None

        self.title("Recepción de cotización")
        ancho = min(1120, self.winfo_screenwidth() - 80)
        alto = min(760, self.winfo_screenheight() - 90)
        self.geometry(f"{ancho}x{alto}")
        self.minsize(940, 620)
        self.configure(fg_color=Colores.BG_APP)
        self.transient(master.winfo_toplevel())
        self.grab_set()
        self._centrar(ancho, alto)

        self._construir_ui()
        self._cargar_nucleos()
        self._cargar_tabla()

    # ----------------------------------------------------------
    def _centrar(self, ancho, alto):
        self.update_idletasks()
        x = (self.winfo_screenwidth() // 2) - (ancho // 2)
        y = (self.winfo_screenheight() // 2) - (alto // 2)
        self.geometry(f"{ancho}x{alto}+{x}+{y}")

    # ==========================================================
    # CONSTRUCCIÓN
    # ==========================================================
    def _construir_ui(self):
        header = ctk.CTkFrame(
            self, fg_color=Colores.PRIMARY, corner_radius=0, height=58,
        )
        header.pack(fill="x", side="top")
        header.pack_propagate(False)

        ctk.CTkLabel(
            header, text="RECEPCIÓN DE COTIZACIÓN",
            font=Fuentes.SUBTITULO, text_color=Colores.TEXT_ON_DARK,
        ).pack(side="left", padx=20)

        ctk.CTkLabel(
            header, text="Captura mensual por militante",
            font=Fuentes.PEQUENA, text_color=Colores.TEXT_ON_DARK,
        ).pack(side="right", padx=20)

        # --- Pie de acciones ---
        footer = ctk.CTkFrame(self, fg_color="transparent")
        footer.pack(fill="x", side="bottom", padx=15, pady=(4, 12))

        self.lbl_resumen = ctk.CTkLabel(
            footer, text="", font=Fuentes.MINI,
            text_color=Colores.TEXT_SECONDARY,
        )
        self.lbl_resumen.pack(side="left")

        ctk.CTkButton(
            footer, text="CANCELAR", command=self.destroy,
            width=115, height=38, font=Fuentes.PEQUENA_BOLD,
            fg_color=Colores.DANGER, hover_color=Colores.DANGER_HOVER,
            corner_radius=Dim.RADIUS_SM,
        ).pack(side="right", padx=(6, 0))

        self.btn_guardar = ctk.CTkButton(
            footer, text="GUARDAR RECEPCIÓN", command=self._guardar,
            width=200, height=38, font=Fuentes.PEQUENA_BOLD,
            fg_color=Colores.SUCCESS, hover_color=Colores.SUCCESS_HOVER,
            corner_radius=Dim.RADIUS_SM,
        )
        self.btn_guardar.pack(side="right")

        # --- Panel de captura ---
        captura = ctk.CTkFrame(
            self, fg_color=Colores.BG_CARD, corner_radius=Dim.RADIUS,
            border_width=1, border_color=Colores.BORDER,
        )
        captura.pack(fill="x", side="bottom", padx=15, pady=(0, 8))

        self.lbl_militante = ctk.CTkLabel(
            captura, text="Seleccione un militante de la tabla",
            font=Fuentes.PEQUENA_BOLD, text_color=Colores.TEXT_PRIMARY,
            anchor="w",
        )
        self.lbl_militante.pack(fill="x", padx=14, pady=(10, 4))

        fila_captura = ctk.CTkFrame(captura, fg_color="transparent")
        fila_captura.pack(fill="x", padx=14, pady=(0, 6))

        ctk.CTkLabel(
            fila_captura, text="Ingreso del mes:",
            font=Fuentes.PEQUENA_BOLD, text_color=Colores.TEXT_PRIMARY,
        ).pack(side="left")

        self.entry_ingreso = ctk.CTkEntry(
            fila_captura, width=150, height=32, font=Fuentes.NORMAL,
            justify="right", border_color=Colores.BORDER,
            fg_color=Colores.BG_CARD_ALT,
        )
        self.entry_ingreso.pack(side="left", padx=(4, 18))
        self.entry_ingreso.bind("<KeyRelease>", lambda _: self._recalcular())
        self.entry_ingreso.bind("<FocusOut>", self._al_salir_ingreso)
        self.entry_ingreso.bind("<Return>", lambda _: self._aplicar())

        ctk.CTkLabel(
            fila_captura, text="Cuota calculada:",
            font=Fuentes.PEQUENA_BOLD, text_color=Colores.TEXT_PRIMARY,
        ).pack(side="left")

        self.lbl_cuota = ctk.CTkLabel(
            fila_captura, text="$ 0", font=Fuentes.NORMAL_BOLD,
            text_color=Colores.ACCENT, width=90, anchor="w",
        )
        self.lbl_cuota.pack(side="left", padx=(4, 18))

        ctk.CTkLabel(
            fila_captura, text="Forma:",
            font=Fuentes.PEQUENA_BOLD, text_color=Colores.TEXT_PRIMARY,
        ).pack(side="left")

        self.combo_forma = ctk.CTkComboBox(
            fila_captura, values=list(FORMAS_PAGO), width=150, height=32,
            font=Fuentes.PEQUENA, state="readonly",
            border_color=Colores.BORDER, fg_color=Colores.BG_CARD_ALT,
            button_color=Colores.ACCENT,
            button_hover_color=Colores.ACCENT_HOVER,
            dropdown_font=Fuentes.PEQUENA,
        )
        self.combo_forma.set("EFECTIVO")
        self.combo_forma.pack(side="left", padx=(4, 18))

        self.var_recibido = ctk.BooleanVar(value=True)
        ctk.CTkSwitch(
            fila_captura, text="Recibido", variable=self.var_recibido,
            font=Fuentes.PEQUENA_BOLD, text_color=Colores.TEXT_PRIMARY,
            progress_color=Colores.SUCCESS,
        ).pack(side="left")

        ctk.CTkButton(
            fila_captura, text="Aplicar", command=self._aplicar,
            width=100, height=32, font=Fuentes.PEQUENA_BOLD,
            fg_color=Colores.ACCENT, hover_color=Colores.ACCENT_HOVER,
            corner_radius=Dim.RADIUS_SM,
        ).pack(side="right", padx=(6, 0))

        ctk.CTkButton(
            fila_captura, text="Limpiar", command=self._limpiar_fila,
            width=90, height=32, font=Fuentes.PEQUENA_BOLD,
            fg_color=Colores.MUTED, hover_color=Colores.MUTED_HOVER,
            corner_radius=Dim.RADIUS_SM,
        ).pack(side="right")

        # --- Configuración ---
        config = ctk.CTkFrame(
            self, fg_color=Colores.BG_CARD, corner_radius=Dim.RADIUS,
            border_width=1, border_color=Colores.BORDER,
        )
        config.pack(fill="x", side="top", padx=15, pady=(12, 8))

        fila_config = ctk.CTkFrame(config, fg_color="transparent")
        fila_config.pack(fill="x", padx=14, pady=11)

        ctk.CTkLabel(
            fila_config, text="Núcleo:", font=Fuentes.PEQUENA_BOLD,
            text_color=Colores.TEXT_PRIMARY,
        ).pack(side="left")

        self.combo_nucleo = ctk.CTkComboBox(
            fila_config, values=["(Sin núcleos)"], width=240, height=30,
            font=Fuentes.PEQUENA, state="readonly",
            border_color=Colores.BORDER, fg_color=Colores.BG_CARD_ALT,
            button_color=Colores.ACCENT, button_hover_color=Colores.ACCENT_HOVER,
            command=lambda _: self._al_cambiar_filtro(),
        )
        self.combo_nucleo.pack(side="left", padx=(4, 18))

        ctk.CTkLabel(
            fila_config, text="Mes:", font=Fuentes.PEQUENA_BOLD,
            text_color=Colores.TEXT_PRIMARY,
        ).pack(side="left")

        self.combo_mes = ctk.CTkComboBox(
            fila_config, values=MESES, width=125, height=30,
            font=Fuentes.PEQUENA, state="readonly",
            border_color=Colores.BORDER, fg_color=Colores.BG_CARD_ALT,
            button_color=Colores.ACCENT, button_hover_color=Colores.ACCENT_HOVER,
            command=lambda _: self._al_cambiar_filtro(),
        )
        self.combo_mes.set(MESES[datetime.now().month - 1])
        self.combo_mes.pack(side="left", padx=(4, 14))

        ctk.CTkLabel(
            fila_config, text="Año:", font=Fuentes.PEQUENA_BOLD,
            text_color=Colores.TEXT_PRIMARY,
        ).pack(side="left")

        anios = {datetime.now().year, datetime.now().year + 1}
        anios.update(listar_anios_pago())
        self.combo_anio = ctk.CTkComboBox(
            fila_config, values=[str(a) for a in sorted(anios, reverse=True)],
            width=95, height=30, font=Fuentes.PEQUENA, state="readonly",
            border_color=Colores.BORDER, fg_color=Colores.BG_CARD_ALT,
            button_color=Colores.ACCENT, button_hover_color=Colores.ACCENT_HOVER,
            command=lambda _: self._al_cambiar_filtro(),
        )
        self.combo_anio.set(str(datetime.now().year))
        self.combo_anio.pack(side="left")

        # --- Tabla ---
        tabla_card = ctk.CTkFrame(
            self, fg_color=Colores.BG_CARD, corner_radius=Dim.RADIUS,
            border_width=1, border_color=Colores.BORDER,
        )
        tabla_card.pack(fill="both", expand=True, padx=15, pady=(0, 8))

        cabecera = ctk.CTkFrame(tabla_card, fg_color="transparent")
        cabecera.pack(fill="x", padx=14, pady=(10, 4))

        ctk.CTkLabel(
            cabecera, text="MILITANTES DEL NÚCLEO",
            font=Fuentes.ENCABEZADO, text_color=Colores.TEXT_PRIMARY,
        ).pack(side="left")

        self.lbl_periodo = ctk.CTkLabel(
            cabecera, text="", font=Fuentes.MINI,
            text_color=Colores.TEXT_SECONDARY,
        )
        self.lbl_periodo.pack(side="right")

        configurar_estilo_treeview("RecepcionCotizacion")

        self.tabla = TablaScroll(
            tabla_card,
            columnas=("no", "ci", "nombre", "ingreso", "cuota", "forma",
                      "recibido"),
            encabezados={
                "no": "No.",
                "ci": "CI",
                "nombre": "Nombre y apellidos",
                "ingreso": "Ingreso",
                "cuota": "Cuota",
                "forma": "Forma de pago",
                "recibido": "Recibido",
            },
            estilo="RecepcionCotizacion",
            height=10,
            anchos_minimos={
                "no": 40, "ci": 100, "nombre": 260, "ingreso": 100,
                "cuota": 90, "forma": 120, "recibido": 85,
            },
            anchos_maximos={
                "no": 55, "ci": 150, "nombre": 520, "ingreso": 140,
                "cuota": 120, "forma": 160, "recibido": 110,
            },
            anchors={
                "no": "center", "ci": "center", "nombre": "w", "ingreso": "e",
                "cuota": "e", "forma": "center", "recibido": "center",
            },
            pesos={"nombre": 4, "ci": 1},
        )
        self.tabla.pack(fill="both", expand=True, padx=14, pady=(0, 12))
        self.tree = self.tabla.tree
        self.tree.tag_configure("recibido", foreground=Colores.SUCCESS)
        self.tree.tag_configure("pendiente", foreground=Colores.TEXT_SECONDARY)
        self.tree.bind("<<TreeviewSelect>>", self._al_seleccionar)

    # ==========================================================
    # CARGA
    # ==========================================================
    def _cargar_nucleos(self):
        nucleos = listar_nucleos()
        if self.nucleo_forzado is not None:
            valor = self.nucleo_forzado or "(Sin núcleo)"
            self.combo_nucleo.configure(values=[valor])
            self.combo_nucleo.set(valor)
            self.combo_nucleo.configure(state="disabled")
            return

        valores = nucleos or ["(Sin núcleos)"]
        self.combo_nucleo.configure(values=valores)
        self.combo_nucleo.set(valores[0])

    def _nucleo_actual(self) -> str:
        valor = self.combo_nucleo.get().strip()
        if valor in ("", "(Sin núcleos)", "(Sin núcleo)"):
            return ""
        return valor

    def _periodo_actual(self):
        mes = self.combo_mes.get().strip()
        try:
            anio = int(self.combo_anio.get())
        except (TypeError, ValueError):
            anio = None
        return mes, anio

    def _al_cambiar_filtro(self):
        if any(d.get("cambiado") for d in self._filas.values()):
            if not messagebox.askyesno(
                "Capturas sin guardar",
                "Hay ingresos capturados sin guardar. ¿Desea descartarlos?",
                parent=self,
            ):
                self._restaurar_filtro()
                return
        self._cargar_tabla()

    def _restaurar_filtro(self):
        if not self._filtro_actual:
            return
        nucleo, mes, anio = self._filtro_actual
        if nucleo:
            self.combo_nucleo.set(nucleo)
        self.combo_mes.set(mes)
        self.combo_anio.set(anio)

    def _cargar_tabla(self):
        self._filtro_actual = (
            self.combo_nucleo.get(), self.combo_mes.get(),
            self.combo_anio.get(),
        )
        for item in self.tree.get_children():
            self.tree.delete(item)
        self._filas.clear()

        nucleo = self._nucleo_actual()
        mes, anio = self._periodo_actual()
        if not nucleo or not mes or anio is None:
            self.lbl_periodo.configure(text="")
            self._actualizar_resumen()
            self.tabla.autoajustar()
            return

        self.lbl_periodo.configure(text=f"{mes} {anio}")
        for indice, militante in enumerate(
            listar_militantes(nucleo), start=1
        ):
            pago = obtener_pago(militante["id"], mes, anio)
            ingreso = _neto_pago(pago) if pago else 0.0
            cuota = (
                calcular_cuota_redondeada(ingreso) if ingreso > 0 else 0
            )
            forma = (
                str(pago.get("forma_pago") or "EFECTIVO").upper()
                if pago else "EFECTIVO"
            )
            if forma not in FORMAS_PAGO:
                forma = "EFECTIVO"
            recibido = bool(pago and pago.get("pagado") == "SI")

            iid = str(militante["id"])
            self._filas[iid] = {
                "militante": militante,
                "pago_id": pago["id"] if pago else None,
                "ingreso": ingreso,
                "cuota": cuota,
                "forma": forma,
                "recibido": recibido,
                "recibido_original": recibido,
                "cambiado": False,
                "codigo_pago": (pago.get("codigo_pago") or "") if pago else "",
            }
            self.tree.insert(
                "", "end", iid=iid,
                values=self._valores_fila(iid, indice),
                tags=("recibido",) if recibido else ("pendiente",),
            )

        self._actualizar_resumen()
        self.tabla.autoajustar()

    def _valores_fila(self, iid: str, numero: int | None = None):
        datos = self._filas[iid]
        militante = datos["militante"]
        if numero is None:
            try:
                numero = self.tree.index(iid) + 1
            except Exception:
                numero = len(self.tree.get_children()) + 1
        return (
            numero,
            militante["ci"],
            militante["nombre"],
            formatear_moneda(datos["ingreso"]) if datos["ingreso"] else "",
            formatear_moneda(datos["cuota"]) if datos["cuota"] else "",
            datos["forma"].capitalize(),
            "Sí" if datos["recibido"] else "No",
        )

    # ==========================================================
    # CAPTURA
    # ==========================================================
    def _seleccionado(self) -> str | None:
        seleccion = self.tree.selection()
        return seleccion[0] if seleccion else None

    def _al_seleccionar(self, event=None):
        iid = self._seleccionado()
        if not iid or iid not in self._filas:
            self.lbl_militante.configure(
                text="Seleccione un militante de la tabla"
            )
            self.entry_ingreso.delete(0, "end")
            self.lbl_cuota.configure(text="$ 0")
            self.combo_forma.set("EFECTIVO")
            self.var_recibido.set(True)
            return

        datos = self._filas[iid]
        militante = datos["militante"]
        self.lbl_militante.configure(
            text=f"{militante['ci']} — {militante['nombre']}"
        )
        self.entry_ingreso.delete(0, "end")
        if datos["ingreso"]:
            self.entry_ingreso.insert(
                0, formatear_numero(datos["ingreso"], 2)
            )
        self.lbl_cuota.configure(text=formatear_moneda(datos["cuota"]))
        self.combo_forma.set(datos["forma"])
        self.var_recibido.set(
            datos["recibido"] or datos.get("pago_id") is None
        )
        self.entry_ingreso.focus_set()

    def _recalcular(self):
        try:
            ingreso = parsear_numero(self.entry_ingreso.get())
        except ValueError:
            self.lbl_cuota.configure(text="Valor inválido")
            return
        cuota = calcular_cuota_redondeada(ingreso) if ingreso > 0 else 0
        self.lbl_cuota.configure(text=formatear_moneda(cuota))

    def _al_salir_ingreso(self, event=None):
        texto = self.entry_ingreso.get().strip()
        if not texto:
            self._recalcular()
            return
        try:
            valor = parsear_numero(texto)
        except ValueError:
            return
        self.entry_ingreso.delete(0, "end")
        self.entry_ingreso.insert(0, formatear_numero(valor, 2))
        self._recalcular()

    def _aplicar(self):
        iid = self._seleccionado()
        if not iid or iid not in self._filas:
            messagebox.showwarning(
                "Sin militante",
                "Seleccione un militante de la tabla.",
                parent=self,
            )
            return
        try:
            ingreso = parsear_numero(self.entry_ingreso.get())
        except ValueError:
            messagebox.showwarning(
                "Ingreso inválido",
                "Escriba un ingreso válido, por ejemplo 18000 o 18,000.00.",
                parent=self,
            )
            return
        if ingreso <= 0:
            messagebox.showwarning(
                "Ingreso requerido",
                "El ingreso debe ser mayor que cero para calcular la cuota.",
                parent=self,
            )
            return

        forma = self.combo_forma.get().strip().upper()
        if forma not in FORMAS_PAGO:
            messagebox.showwarning(
                "Forma de pago",
                "Seleccione Efectivo o Transferencia.",
                parent=self,
            )
            return

        datos = self._filas[iid]
        datos["ingreso"] = round(ingreso, 2)
        datos["cuota"] = int(calcular_cuota_redondeada(ingreso))
        datos["forma"] = forma
        datos["recibido"] = bool(self.var_recibido.get())
        datos["cambiado"] = True
        self.tree.item(
            iid,
            values=self._valores_fila(iid),
            tags=("recibido",) if datos["recibido"] else ("pendiente",),
        )
        self._actualizar_resumen()

        # Pasar automáticamente al siguiente militante para agilizar la captura.
        siguiente = self.tree.next(iid)
        if siguiente:
            self.tree.selection_set(siguiente)
            self.tree.see(siguiente)
            self._al_seleccionar()
        else:
            self.entry_ingreso.focus_set()

    def _limpiar_fila(self):
        iid = self._seleccionado()
        if not iid or iid not in self._filas:
            return
        datos = self._filas[iid]
        datos["ingreso"] = 0.0
        datos["cuota"] = 0
        datos["recibido"] = False
        self.tree.item(
            iid, values=self._valores_fila(iid), tags=("pendiente",)
        )
        self.entry_ingreso.delete(0, "end")
        self.lbl_cuota.configure(text="$ 0")
        self.var_recibido.set(False)
        self._actualizar_resumen()

    def _actualizar_resumen(self):
        recibidos = [d for d in self._filas.values() if d["recibido"]]
        total = sum(d["cuota"] for d in recibidos)
        self.lbl_resumen.configure(
            text=(
                f"{len(recibidos)} militante(s) recibido(s) · "
                f"Cuota total: {formatear_moneda(total)}"
            )
        )

    # ==========================================================
    # GUARDADO
    # ==========================================================
    def _guardar(self):
        nucleo = self._nucleo_actual()
        if not nucleo:
            messagebox.showwarning(
                "Sin núcleo",
                "Seleccione un núcleo con militantes registrados.",
                parent=self,
            )
            return
        if (self.usuario.get("rol") == SECRETARIO_NUCLEO
                and (self.usuario.get("nucleo_dirige") or "").strip()
                != nucleo):
            messagebox.showerror(
                "Permiso denegado",
                "Solo puede recepcionar cotizaciones de su núcleo.",
                parent=self,
            )
            return

        mes, anio = self._periodo_actual()
        if not mes or anio is None:
            messagebox.showwarning(
                "Período inválido",
                "Seleccione un mes y un año válidos.",
                parent=self,
            )
            return

        capturados = [
            (iid, datos) for iid, datos in self._filas.items()
            if datos["recibido"] and datos["ingreso"] > 0
        ]
        recibidos = [
            (iid, datos) for iid, datos in capturados
            if datos.get("cambiado") or not datos.get("recibido_original")
        ]
        if not recibidos:
            if capturados:
                messagebox.showinfo(
                    "Sin cambios",
                    "Las filas recibidas ya están guardadas. Modifique al "
                    "menos un ingreso o marque una fila nueva como recibida.",
                    parent=self,
                )
            else:
                messagebox.showinfo(
                    "Sin capturas",
                    "Capture el ingreso de al menos un militante y marque "
                    "'Recibido' antes de guardar.",
                    parent=self,
                )
            return

        total = sum(d["cuota"] for _, d in recibidos)
        resumen = (
            f"Núcleo: {nucleo}\n"
            f"Período: {mes} {anio}\n"
            f"Militantes recibidos: {len(recibidos)}\n"
            f"Cuota total: {formatear_moneda(total)}\n"
        )
        if not messagebox.askyesno(
            "Terminar recepción",
            resumen + "\n¿Desea terminar la recepción y guardar los datos?",
            parent=self,
        ):
            return

        self.resultado = {"guardados": 0, "errores": []}
        for iid, datos in recibidos:
            ingreso = float(datos["ingreso"])
            salario_1ra = round(ingreso / 2, 2)
            salario_2da = round(ingreso - salario_1ra, 2)
            pago_id = datos.get("pago_id")
            if pago_id:
                existente = obtener_pago(
                    datos["militante"]["id"], mes, anio
                )
                pago_id = existente["id"] if existente else None

            ok, mensaje = guardar_pago({
                "pago_id": pago_id,
                "militante_id": datos["militante"]["id"],
                "mes": mes,
                "anio": anio,
                "salario_1ra": salario_1ra,
                "desc_1ra": 0,
                "salario_2da": salario_2da,
                "desc_2da": 0,
                "pagado": "SI",
                "forma_pago": datos["forma"],
                "codigo_pago": datos.get("codigo_pago") or "",
            }, self.usuario)
            if ok:
                self.resultado["guardados"] += 1
            else:
                self.resultado["errores"].append(
                    (datos["militante"]["nombre"], mensaje)
                )

        texto = (
            f"Recepción guardada.\n\n"
            f"Registros guardados: {self.resultado['guardados']}"
        )
        if self.resultado["errores"]:
            texto += f"\nErrores: {len(self.resultado['errores'])}"
            for nombre, mensaje in self.resultado["errores"][:5]:
                texto += f"\n- {nombre}: {mensaje}"
        if self.resultado["guardados"]:
            messagebox.showinfo("Recepción completada", texto, parent=self)
            self.destroy()
        else:
            messagebox.showerror("No se pudo guardar", texto, parent=self)
