"""Dashboard de validación de KPIs (LTE, UMTS y 5G).

Cargue el export NPO Monitoring (Nokia) y se compara automáticamente contra los umbrales de la tecnología
elegida: referencia/KPIs_LTE.xlsx, KPIs_UMTS.xlsx o KPIs_5G.xlsx.
Ejecutar:  streamlit run app.py
"""
from __future__ import annotations

from datetime import timedelta
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

import estilos
import kpi_validator as kv
import umbrales_defecto

BASE = Path(__file__).parent
# Tecnología -> (etiqueta del botón, archivo de umbrales en referencia/)
TECNOLOGIAS = {"LTE": ("LTE · 4G", "KPIs_LTE.xlsx"), "UMTS": ("UMTS · 3G", "KPIs_UMTS.xlsx"), "5G": ("5G · NR", "KPIs_5G.xlsx")}
VERDE, ROJO, GRIS = "#0a7d1e", "#c42f30", "#8a8a8a"
# Color por banda (paleta categórica validada, orden fijo: L, M, R, T, S)
COLOR_BANDA = {"L": "#257de0", "M": "#f47230", "R": "#00b894", "T": "#f2a600", "S": "#ee7fac"}
PALETA = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
FONDO = {"PASA": "#e3f4e6", "NO PASA": "#fbe3e3"}
ICONO = {"PASA": "✓", "NO PASA": "✕", "SIN DATOS": "–", "SIN UMBRAL": "?", "SIN COLUMNA": "∅"}

def fmt(v, umbral=None, estado=None) -> str:
    """Formatea con 2 decimales; agrega decimales si el redondeo esconde una falla (p. ej. 99.9989 vs >= 100)."""
    if pd.isna(v):
        return ""
    for dec in (2, 3, 4):
        txt = f"{v:,.{dec}f}"
        if estado != "NO PASA" or umbral is None or pd.isna(umbral) or round(v, dec) != umbral:
            return txt
    return txt


st.set_page_config(page_title="Validación de KPIs", page_icon="📶", layout="wide")


@st.cache_data(show_spinner="Leyendo umbrales…")
def leer_ref(datos: bytes) -> pd.DataFrame:
    return kv.cargar_referencia(datos)


def buscar_referencia(tec: str) -> Path | None:
    """Busca el Excel de umbrales de la tecnología: referencia/KPIs_X.xlsx, la raíz del repositorio,
    o cualquier .xlsx cuyo nombre contenga 'KPIs_X' (sin importar mayúsculas)."""
    nombre = TECNOLOGIAS[tec][1]
    for p in (BASE / "referencia" / nombre, BASE / nombre):
        if p.exists():
            return p
    clave = nombre.lower().removesuffix(".xlsx")
    return next((p for p in sorted(BASE.rglob("*.xlsx")) if clave in p.name.lower() and ".git" not in p.parts), None)


def cargar_umbrales(tec: str) -> tuple[pd.DataFrame, str]:
    """Umbrales de la tecnología: el Excel del repositorio si existe; si no, la copia incluida en el código."""
    p = buscar_referencia(tec)
    if p is not None:
        return leer_ref(p.read_bytes()), f"{p.name} (repositorio)"
    return kv.cargar_referencia_tabla(umbrales_defecto.UMBRALES[tec]), f"{TECNOLOGIAS[tec][1]} (copia incluida en la app)"


@st.cache_data(show_spinner="Leyendo el archivo de datos… (un export de 10 MB tarda unos segundos)")
def leer_datos(datos: bytes, nombre: str):
    return kv.cargar_mediciones(datos, nombre)


# ------------------------------------------------------------------ barra lateral
with st.sidebar:
    st.header("1 · Archivo a validar")
    f_datos = st.file_uploader("Export NPO Monitoring (.xlsx o .csv)", type=["xlsx", "xlsm", "xls", "csv"])

datos, hoja, tec_det = None, "", None
if f_datos is not None:
    try:
        datos, hoja = leer_datos(f_datos.getvalue(), f_datos.name)
        tec_det = datos.attrs.get("tecnologia")
    except ValueError as e:
        st.error(f"No se pudo leer {f_datos.name}: {e}")
        st.stop()

with st.sidebar:
    st.header("2 · Tecnología y umbrales")
    tec = st.segmented_control(
        "Tecnología", list(TECNOLOGIAS), format_func=lambda t: TECNOLOGIAS[t][0], selection_mode="single",
        default=tec_det or "LTE", key=f"tec_{tec_det}",
        help="Elige qué archivo de umbrales se usa. Al cargar un export se preselecciona según su columna de celda "
             "(LNCEL → LTE, WCEL → UMTS, NRCEL → 5G).") or tec_det or "LTE"
    if tec_det and tec != tec_det:
        st.warning(f"El archivo parece de {TECNOLOGIAS[tec_det][0]} y está validando con umbrales de {TECNOLOGIAS[tec][0]}.")
    arch_ref = TECNOLOGIAS[tec][1]

try:
    ref, ref_nombre = cargar_umbrales(tec)
except ValueError as e:
    st.error(f"{arch_ref} no es válido: {e}")
    st.stop()
with st.sidebar:
    st.caption(f"Umbrales: {ref_nombre}")

ESTILO = estilos.elegir_estilo()
estilos.encabezado(f"Validación de KPIs {TECNOLOGIAS[tec][0]}",
                   "Versión 2026-12-04m · diseño B con banner incluido", ESTILO)

tipo_ref = kv.tipo_referencia(ref)
claves_ref = kv.claves_referencia(ref)
bloques = sorted(ref["bloque"].unique())
with st.sidebar:
    escenario = None
    if tipo_ref == "escenario":
        escenario = st.radio("Escenario", claves_ref, horizontal=True,
                             help=f"{arch_ref} tiene un umbral por escenario; se aplica a todas las celdas.")
    nombres_bloque = {b: f"Bloque {b} — {ref[ref.bloque == b].kpi.nunique()} KPIs" for b in bloques}
    bloque = st.radio("Juego de umbrales", bloques, format_func=nombres_bloque.get,
                      help=f"{arch_ref} trae la lista de KPIs repetida con umbrales distintos. "
                           "Bloque 1 = primera tabla del Excel, bloque 2 = segunda.") if len(bloques) > 1 else bloques[0]

COMO_UMBRAL = {"banda": "el umbral de la banda de cada celda (L, M, R, T, S según el sufijo de la celda)",
               "escenario": f"el umbral del escenario {escenario}",
               "unico": "un único umbral para todas las celdas"}[tipo_ref]
if datos is None:
    st.info(f"⬅️ Cargue el archivo exportado del NPO en la barra lateral. Se compara automáticamente contra "
            f"**{ref_nombre}** usando {COMO_UMBRAL}.")
    st.subheader(f"Umbrales de referencia {TECNOLOGIAS[tec][0]} · bloque {bloque}")
    st.dataframe(kv.referencia_ancha(ref, bloque), hide_index=True, width="stretch")
    st.stop()

datos = kv.asignar_criterio(datos, ref, escenario)
t_min, t_max = datos[kv.COL_TIEMPO].min(), datos[kv.COL_TIEMPO].max()
with st.sidebar:
    st.header("3 · Período y filtros")
    d_fin = t_max.date()
    d_ini = max(t_min.date(), d_fin - timedelta(days=6))
    rango = st.date_input("Período a evaluar", (d_ini, d_fin), min_value=t_min.date(), max_value=t_max.date(),
                          help="Por defecto, los últimos 7 días del archivo.")
    if not isinstance(rango, (list, tuple)) or len(rango) != 2:
        st.info("Seleccione fecha inicial y final.")
        st.stop()
    sitios = sorted(datos[kv.COL_SITIO].dropna().astype(str).unique())
    sel_sitios = st.multiselect("Sitio", sitios, default=sitios)
    bandas = sorted(datos["Banda"].unique())
    sel_bandas = st.multiselect("Banda", bandas, default=bandas) if tipo_ref == "banda" else bandas
    agregacion = st.radio("Valor por celda", ["peor", "promedio"],
                          format_func={"peor": "Valores reales hora a hora (peor hora del informe)",
                                       "promedio": "Promedio del período (Max* usa el máximo)"}.get,
                          help="Hora a hora: una celda NO PASA si alguna hora real del informe está fuera de umbral; "
                               "se muestra el valor real de esa hora con su fecha y hora.")
    rtwp_madrugada = st.checkbox("RTWP solo de 2 a 4 h", value=True,
                                 help="Criterio de la hoja Graficos: RTWP <= -92 dBm (2 am a 4 am). "
                                      "Las antenas con valor 0 (no instaladas) se ignoran.")
    _ini, _fin = pd.Timestamp(rango[0]), pd.Timestamp(rango[1]) + pd.Timedelta(days=1)
    _t = datos[kv.COL_TIEMPO]
    horas_periodo = sorted(_t[(_t >= _ini) & (_t < _fin)].dropna().unique())
    horas_excluidas = st.multiselect(
        "Excluir horas (eventos conocidos)", horas_periodo,
        format_func=lambda h: f"{pd.Timestamp(h):%d/%m/%Y %H:%M}",
        help="Horas con mantenimiento, cortes u otros eventos conocidos. Se quitan de la evaluación, "
             "de las gráficas y del reporte para todas las celdas y KPIs.")

inicio = pd.Timestamp(rango[0])
fin = pd.Timestamp(rango[1]) + pd.Timedelta(days=1)
filtro = datos[datos[kv.COL_SITIO].astype(str).isin(sel_sitios) & datos["Banda"].isin(sel_bandas)]
if horas_excluidas:
    filtro = filtro[~filtro[kv.COL_TIEMPO].isin(pd.to_datetime(horas_excluidas))]
    st.info("Horas excluidas por evento conocido: " +
            ", ".join(f"{pd.Timestamp(h):%d/%m/%Y %H:%M}" for h in horas_excluidas))
horas_rtwp = (2, 4) if rtwp_madrugada else None
res = kv.evaluar(filtro, ref, bloque, inicio, fin, horas_rtwp, agregacion)
if res.empty:
    st.warning("No hay datos en el período o con los filtros seleccionados.")
    st.stop()

# ------------------------------------------------------------------ resumen
ver = kv.veredicto(res)
n_celdas = res["celda"].nunique()
fallas = res[res["estado"] == "NO PASA"]
cont = res["estado"].value_counts()
st.caption(f"{f_datos.name} · hoja «{hoja}» · {len(filtro):,} registros horarios · "
           f"{inicio:%d/%m/%Y} a {fin - pd.Timedelta(days=1):%d/%m/%Y} · referencia {ref_nombre}, bloque {bloque}")

c1, c2, c3, c4 = st.columns([1.4, 1, 1, 1])
with c1:
    color = ROJO if ver == "NO PASA" else VERDE if ver == "PASA" else GRIS
    detalle = (f"{fallas['celda'].nunique()} de {n_celdas} celdas con KPIs fuera de umbral" if ver == "NO PASA"
               else f"Las {n_celdas} celdas cumplen todos los KPIs")
    st.markdown(f"<div style='border-left:6px solid {color};padding:6px 14px'>"
                f"<div style='font-size:14px;opacity:.7'>Veredicto del período</div>"
                f"<div style='font-size:34px;font-weight:700;color:{color}'>{ICONO.get(ver, '')} {ver}</div>"
                f"<div style='font-size:14px;opacity:.7'>{detalle}</div></div>", unsafe_allow_html=True)
c2.metric("Evaluaciones que pasan", f"{cont.get('PASA', 0)}", f"de {cont.get('PASA', 0) + cont.get('NO PASA', 0)}", delta_color="off")
c3.metric("No pasan", f"{cont.get('NO PASA', 0)}", f"{fallas['kpi'].nunique()} KPIs distintos", delta_color="off")
c4.metric("Sin datos / sin columna", f"{cont.get('SIN DATOS', 0) + cont.get('SIN COLUMNA', 0) + cont.get('SIN UMBRAL', 0)}",
          "celda × KPI", delta_color="off")

faltan = [k for k, c in kv.mapear_columnas(ref[ref.bloque == bloque], datos).items() if c is None]
if faltan:
    st.warning("Estos KPIs de la referencia no están como columna en el archivo: " + ", ".join(faltan))

orden_kpi = res.drop_duplicates("kpi").sort_values("orden")["kpi"].tolist()
(t_mat, t_graf, t_fal, t_ten, t_dia, t_ref) = st.tabs(
    ["Matriz celda × KPI", "Gráficas por KPI", f"Fallas ({len(fallas)})", "Tendencia horaria", "Evolución diaria", f"Umbrales {tec}"])

# ------------------------------------------------------------------ matriz
with t_mat:
    por_kpi = (res.assign(f=res.estado.eq("NO PASA")).groupby("kpi")["f"].sum().reindex(orden_kpi))
    fig_k = go.Figure(go.Bar(x=por_kpi.values, y=por_kpi.index, orientation="h", marker_color=ROJO,
                             hovertemplate="%{y}: %{x} celdas no pasan<extra></extra>"))
    fig_k.update_layout(height=max(260, 22 * len(orden_kpi)), margin=dict(l=10, r=10, t=30, b=10),
                        title="Celdas que no pasan, por KPI", yaxis=dict(autorange="reversed"),
                        xaxis=dict(title=None, dtick=1, rangemode="tozero"))

    def celda_txt(x):
        if pd.isna(x.valor):
            return ICONO.get(x.estado, "")
        txt = f"{ICONO.get(x.estado, '')} {fmt(x.valor, x.umbral, x.estado)}"
        if x.estado == "NO PASA" and pd.notna(x.peor_hora):
            txt += f" · {x.peor_hora:%d/%m %H:%M}" if agregacion == "peor" else ""
            txt += f" ({x.horas_fuera}/{x.horas} h fuera)" if x.horas_fuera else ""
        return txt
    texto = res.assign(t=[celda_txt(x) for x in res.itertuples()])
    mat_txt = texto.pivot_table(index="celda", columns="kpi", values="t", aggfunc="first").reindex(columns=orden_kpi)
    mat_est = res.pivot_table(index="celda", columns="kpi", values="estado", aggfunc="first").reindex(columns=orden_kpi)
    estilo = mat_txt.style.apply(
        lambda _: mat_est.map(lambda e: f"background-color:{FONDO.get(e, '#f1f1f1')};color:"
                                         f"{ROJO if e == 'NO PASA' else VERDE if e == 'PASA' else GRIS}"), axis=None)
    st.dataframe(estilo, width="stretch", height=min(38 * (len(mat_txt) + 1) + 4, 760))
    st.caption(("Cada casilla muestra UNA sola hora: la peor hora real del período (no todas las horas). En las fallas: fecha/hora de esa hora "
                "y (horas fuera / horas evaluadas); p. ej. (1/154 h fuera) = solo esa hora incumple, las demás cumplen. "
                if agregacion == "peor" else "Promedio del período; (n h) = horas reales fuera de umbral. ") +
               "✓ pasa · ✕ no pasa · – sin datos en el período · ∅ la columna no está en el archivo. "
               f"Umbral aplicado: {COMO_UMBRAL}.")
    if por_kpi.sum():
        st.plotly_chart(fig_k, width="stretch")

# ------------------------------------------------------------------ gráficas por KPI
with t_graf:
    celdas_all = sorted(filtro[kv.COL_CELDA].unique())
    def_cel = [fallas["celda"].iloc[0]] if len(fallas) else celdas_all[:1]
    g1, g2, g3 = st.columns([2, 1, 1.3])
    sel_cel = g1.multiselect("Celda", celdas_all, default=def_cel, max_selections=4,
                             help="Como el filtro de celdas del Excel. Hasta 4 celdas para que la gráfica se lea bien.")
    fecha_mos = g2.date_input("Fecha MOS (línea roja)", value=inicio.date(), min_value=t_min.date(), max_value=t_max.date(),
                              help="Por defecto, el inicio del período evaluado.")
    rango_g = g3.radio("Eje de tiempo", ["7 días antes del MOS → fin del período", "Solo período evaluado", "Todo el archivo"])
    o1, o2, o3 = st.columns(3)
    solo_fallas = o1.checkbox("Solo KPIs con fallas", value=False)
    ver_diario = o2.checkbox("Promedio diario (línea gruesa)", value=True)
    escala_completa = o3.checkbox("Escala completa", value=False,
                                  help="Desmarcado: la escala se ajusta a los valores normales y los extremos se marcan "
                                       "con ▼/▲ rojos en el borde (pase el mouse para ver su valor real).")
    if not sel_cel:
        st.info("Seleccione al menos una celda.")
    else:
        mos = pd.Timestamp(fecha_mos)
        x0 = {"Solo período evaluado": inicio, "Todo el archivo": t_min}.get(rango_g, mos - pd.Timedelta(days=7))
        x1 = t_max + pd.Timedelta(hours=1) if rango_g == "Todo el archivo" else fin
        base = filtro[filtro[kv.COL_CELDA].isin(sel_cel) & (filtro[kv.COL_TIEMPO] >= x0) & (filtro[kv.COL_TIEMPO] < x1)]
        r_b = ref[ref.bloque == bloque]
        mapa_g = kv.mapear_columnas(r_b, datos)
        crit_de = filtro.drop_duplicates(kv.COL_CELDA).set_index(kv.COL_CELDA)["Criterio"].to_dict()
        kpis_g = [k for k in orden_kpi if not solo_fallas or k in set(fallas["kpi"])]
        dias = max(1, (x1 - x0).days)
        for kpi in kpis_g:
            col = mapa_g.get(kpi)
            r_k = r_b[r_b.kpi == kpi]
            if col is None or r_k.empty:
                continue
            op, uni, kid = r_k.operador.iloc[0], r_k.unidad.iloc[0], r_k.kpi_id.iloc[0]
            fn_op = kv.OPERADORES[op]
            pct = "%" if "%" in uni else ""
            series = {}
            for c in sel_cel:
                g = base[base[kv.COL_CELDA] == c].sort_values(kv.COL_TIEMPO)
                s = pd.Series(kv.serie_kpi(g, col, kpi, uni).values, index=g[kv.COL_TIEMPO].values).dropna()
                s = s.groupby(level=0).mean()  # horas repetidas en el export: se promedian
                if len(s):
                    series[c] = s
            if not series:
                continue
            umb_cel = {c: r_k.loc[r_k.banda == crit_de[c], "umbral"].iloc[0]
                       if (r_k.banda == crit_de[c]).any() else float("nan") for c in series}
            umbrales = sorted({u for u in umb_cel.values() if pd.notna(u)})
            todos = pd.concat(series.values())
            # Escala: ajustada a los valores normales (percentil 2–98) + umbral, salvo "escala completa"
            lo_d, hi_d = (todos.min(), todos.max()) if escala_completa else (todos.quantile(0.02), todos.quantile(0.98))
            lo, hi = min([lo_d] + umbrales), max([hi_d] + umbrales)
            pad = (hi - lo) * 0.12 or max(abs(hi) * 0.01, 0.5)
            y_lo, y_hi = lo - pad, hi + pad
            if pct and hi <= 100:
                y_hi = min(y_hi, 100 + pad * 0.6)

            fig = go.Figure()
            if len(umbrales) == 1:  # zona fuera de umbral sombreada en rojo
                u = umbrales[0]
                if op in (">=", ">"):
                    fig.add_hrect(y0=y_lo, y1=u, fillcolor=ROJO, opacity=0.07, line_width=0, layer="below")
                else:
                    fig.add_hrect(y0=u, y1=y_hi, fillcolor=ROJO, opacity=0.07, line_width=0, layer="below")
            for u in umbrales:
                bandas_u = ", ".join(sorted({crit_de[c] for c, x in umb_cel.items() if x == u}))
                txt = f"Umbral {op} {u:g}{pct}" + (f" (banda {bandas_u})" if len(umbrales) > 1 else "")
                fig.add_hline(y=u, line=dict(color="#3d3d3d", width=2, dash="dash"),
                              annotation_text=txt, annotation_position="top left",
                              annotation_font=dict(size=12, color="#3d3d3d"), annotation_bgcolor="rgba(255,255,255,.85)")
            fuera = []
            for i, (c, s) in enumerate(series.items()):
                color, corto, u = PALETA[i % len(PALETA)], c.rsplit("_", 1)[-1], umb_cel[c]
                # reindexar por hora para que los huecos de datos se vean como huecos
                s_h = s.reindex(pd.date_range(s.index.min(), s.index.max(), freq="h"))
                fig.add_trace(go.Scatter(
                    x=s_h.index, y=s_h.clip(y_lo, y_hi), mode="lines", name=f"{corto} · horario",
                    line=dict(width=1.3 if ver_diario else 2, color=color), opacity=0.45 if ver_diario else 1,
                    customdata=s_h.values, legendgroup=c, connectgaps=False,
                    hovertemplate=f"{corto} %{{x|%d/%m %H:%M}}: %{{customdata:,.2f}} {uni}<extra></extra>"))
                s_eval = s  # horas que cuenta la evaluación (RTWP: solo de 2 a 4 h si está marcado)
                if horas_rtwp and kv.es_rtwp(kpi, uni):
                    s_eval = s[(s.index.hour >= horas_rtwp[0]) & (s.index.hour <= horas_rtwp[1])]
                if ver_diario:
                    d = s_eval.groupby(s_eval.index.normalize()).agg("max" if kv.norm(kpi).startswith("max") else "mean")
                    fig.add_trace(go.Scatter(
                        x=d.index + pd.Timedelta(hours=12), y=d.clip(y_lo, y_hi), mode="lines+markers",
                        name=f"{corto} · promedio diario", line=dict(width=3.5, color=color),
                        marker=dict(size=8, color=color, line=dict(width=1.5, color="white")), legendgroup=c,
                        customdata=d.values, hovertemplate=f"{corto} día %{{x|%d/%m}}: %{{customdata:,.2f}} {uni}<extra></extra>"))
                if pd.notna(u):  # horas que no cumplen: punto rojo
                    ko = s_eval[~fn_op(s_eval, u)]
                    if len(ko):
                        fig.add_trace(go.Scatter(
                            x=ko.index, y=ko.clip(y_lo, y_hi), mode="markers", name=f"{corto} · hora fuera de umbral",
                            marker=dict(size=7, color=ROJO, symbol="circle", line=dict(width=1, color="white")),
                            customdata=ko.values, legendgroup=c,
                            hovertemplate=f"{corto} %{{x|%d/%m %H:%M}}: %{{customdata:,.2f}} {uni} ✕<extra></extra>"))
                fuera += [(t, v) for t, v in s.items() if v < y_lo or v > y_hi]
            if fuera:
                ft, fv = zip(*fuera)
                fig.add_trace(go.Scatter(
                    x=list(ft), y=[y_lo if v < y_lo else y_hi for v in fv], mode="markers", name="Valor fuera de escala",
                    marker=dict(symbol=["triangle-down" if v < y_lo else "triangle-up" for v in fv], size=11, color=ROJO),
                    customdata=list(fv), hovertemplate="%{x|%d/%m %H:%M}: %{customdata:,.2f} " + uni + " (fuera de escala)<extra></extra>"))
            if x0 <= mos <= x1:
                fig.add_vline(x=mos, line=dict(color=ROJO, width=2.5, dash="dash"))
                fig.add_annotation(x=mos, y=1.0, yref="paper", text=f"<b>MOS {mos:%d/%m}</b>", showarrow=False,
                                   yanchor="bottom", font=dict(color=ROJO, size=12))
            # Resumen del período evaluado para el título
            rr = res[(res.kpi == kpi) & res.celda.isin(sel_cel)]
            partes = []
            for _, x in rr.iterrows():
                if pd.notna(x.valor):
                    ic = "✓" if x.estado == "PASA" else "✕" if x.estado == "NO PASA" else "–"
                    cl = VERDE if x.estado == "PASA" else ROJO if x.estado == "NO PASA" else GRIS
                    partes.append(f"<span style='color:{cl}'>{ic} {x.celda.rsplit('_', 1)[-1]}: {fmt(x.valor, x.umbral, x.estado)}{pct}"
                                  f" · {x.pct_ok:.0f}% h en umbral</span>")
            u_txt = " / ".join(f"{op} {u:g}{pct}" for u in umbrales) or "sin umbral"
            if horas_rtwp and kv.es_rtwp(kpi, uni):
                u_txt += f", evaluado de {horas_rtwp[0]} a {horas_rtwp[1]} h"
            fig.update_layout(
                title=dict(text=f"<b>{kid} - {kpi} ({u_txt})</b><br><span style='font-size:13px'>"
                                f"Período evaluado: {' &nbsp; '.join(partes)}</span>", x=0.01, xanchor="left", font=dict(size=17)),
                height=430, margin=dict(l=10, r=20, t=88, b=10), hovermode="closest", plot_bgcolor="white",
                font=dict(size=13),
                yaxis=dict(title=uni, range=[y_lo, y_hi], gridcolor="#ececec", zeroline=False, showline=True,
                           linecolor="#bdbdbd", tickformat=",.4~g", ticks="outside"),
                xaxis=dict(range=[x0, x1], tickformat="%d/%m", dtick=86400000 * (1 if dias <= 16 else 2 if dias <= 32 else 4),
                           tickangle=0, gridcolor="#f2f2f2", showline=True, linecolor="#bdbdbd", ticks="outside"),
                legend=dict(orientation="h", x=0, y=-0.12, yanchor="top", font=dict(size=12)))
            st.plotly_chart(fig, width="stretch", key=f"g_{kid}_{kpi}")
            st.divider()
        st.caption("Línea fina: valor horario · línea gruesa: promedio diario (Max* usa el máximo) · puntos rojos: horas fuera de "
                   "umbral · franja roja: zona que no cumple · línea gris punteada: umbral de la referencia · línea roja vertical: "
                   "fecha MOS · ▼/▲: valores extremos fuera de la escala ajustada.")

# ------------------------------------------------------------------ fallas
with t_fal:
    if fallas.empty:
        st.success("Ninguna celda está fuera de umbral en el período seleccionado.")
    else:
        vista = fallas[["kpi", "kpi_id", "celda", "banda", "valor", "peor_valor", "peor_hora", "horas_fuera",
                        "operador", "umbral", "unidad", "pct_ok", "horas"]]
        st.dataframe(
            vista.sort_values(["kpi", "celda"]), hide_index=True, width="stretch",
            column_config={
                "kpi": "KPI", "kpi_id": "ID", "celda": "Celda", "banda": "Criterio" if tipo_ref != "banda" else "Banda",
                "valor": st.column_config.NumberColumn("Valor evaluado", format="%.4f"),
                "peor_valor": st.column_config.NumberColumn("Peor hora (valor real)", format="%.4f"),
                "peor_hora": st.column_config.DatetimeColumn("Fecha/hora peor", format="DD/MM/YYYY HH:mm"),
                "horas_fuera": "Horas fuera",
                "operador": "Op.", "umbral": st.column_config.NumberColumn("Umbral", format="%.2f"),
                "unidad": "Unidad",
                "pct_ok": st.column_config.ProgressColumn("% horas en umbral", format="%.0f%%", min_value=0, max_value=100),
                "horas": "Horas"})
    meta = {"Archivo": f_datos.name, "Hoja": hoja, "Referencia": ref_nombre, "Bloque de umbrales": bloque,
            "Desde": f"{inicio:%Y-%m-%d}", "Hasta": f"{fin - pd.Timedelta(days=1):%Y-%m-%d}",
            "Valor por celda": agregacion, "RTWP 2-4 h": rtwp_madrugada,
            "Horas excluidas": ", ".join(f"{pd.Timestamp(h):%d/%m/%Y %H:%M}" for h in horas_excluidas) or "ninguna", "Veredicto": ver,
            "Celdas": n_celdas, "Evaluaciones NO PASA": int(cont.get("NO PASA", 0))}
    st.download_button("⬇️ Descargar reporte Excel", kv.reporte_excel(res, kv.referencia_ancha(ref, bloque), meta),
                       file_name=f"validacion_kpis_{inicio:%Y%m%d}_{fin - pd.Timedelta(days=1):%Y%m%d}.xlsx",
                       mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

# ------------------------------------------------------------------ tendencia
with t_ten:
    a, b = st.columns(2)
    celdas = sorted(res["celda"].unique())
    def_celda = fallas["celda"].iloc[0] if len(fallas) else celdas[0]
    def_kpi = fallas["kpi"].iloc[0] if len(fallas) else orden_kpi[0]
    celda = a.selectbox("Celda", celdas, index=celdas.index(def_celda))
    kpi = b.selectbox("KPI", orden_kpi, index=orden_kpi.index(def_kpi))
    fila = res[(res.celda == celda) & (res.kpi == kpi)].iloc[0]
    col = kv.mapear_columnas(ref[ref.kpi == kpi], datos).get(kpi)
    if col is None:
        st.info("Este KPI no está en el archivo.")
    else:
        g = filtro[filtro[kv.COL_CELDA] == celda]
        serie = pd.DataFrame({"t": g[kv.COL_TIEMPO], "v": kv.serie_kpi(g, col, kpi, fila.unidad)}).dropna().sort_values("t")
        fig = px.line(serie, x="t", y="v", labels={"t": "", "v": f"{kpi} {fila.unidad}"})
        fig.update_traces(line=dict(width=1.6, color="#257de0"), hovertemplate="%{x|%d/%m %H:%M}: %{y:,.2f}<extra></extra>")
        fig.add_vrect(x0=inicio, x1=fin, fillcolor="#1d2bd8", opacity=0.06, line_width=0,
                      annotation_text="período evaluado", annotation_position="top left")
        if pd.notna(fila.umbral):
            fig.add_hline(y=fila.umbral, line_dash="dash", line_color=ROJO, line_width=2,
                          annotation_text=f"umbral {fila.operador} {fila.umbral:g}", annotation_position="bottom right")
        fig.update_layout(height=420, margin=dict(l=10, r=10, t=30, b=10), hovermode="x unified",
                          title=f"{celda} · {kpi}")
        st.plotly_chart(fig, width="stretch")
        st.markdown(f"**{ICONO.get(fila.estado, '')} {fila.estado}** · valor {fmt(fila.valor, fila.umbral, fila.estado)} {fila.unidad} frente al umbral "
                    f"{fila.operador} {fila.umbral:g} ({"banda " if tipo_ref == "banda" else ""}{fila.banda}) · {fila.pct_ok:.0f}% de {fila.horas} horas dentro de umbral · "
                    f"peor hora real: {fmt(fila.peor_valor, fila.umbral, fila.estado)} el {fila.peor_hora:%d/%m/%Y %H:%M}"
                    if pd.notna(fila.valor) else f"**{fila.estado}**")
        if kv.es_rtwp(kpi, fila.unidad) and rtwp_madrugada:
            st.caption("La gráfica muestra todas las horas; la evaluación usa solo de 2 a 4 h.")

# ------------------------------------------------------------------ diario
with t_dia:
    kpi_d = st.selectbox("KPI", orden_kpi, index=orden_kpi.index(def_kpi), key="kpi_dia")
    dia = kv.evaluar_por_dia(filtro, ref, bloque, kpi_d, inicio, fin, horas_rtwp)
    if dia.empty:
        st.info("Sin datos diarios para este KPI.")
    else:
        dia["estado"] = dia["pasa"].map({True: "PASA", False: "NO PASA"})
        heat = dia.pivot_table(index=kv.COL_CELDA, columns="Día", values="pasa", aggfunc="first").astype(float)
        val = dia.pivot_table(index=kv.COL_CELDA, columns="Día", values="valor", aggfunc="first").reindex_like(heat)
        fig_d = go.Figure(go.Heatmap(
            z=heat.values, x=[d.strftime("%d/%m") for d in heat.columns], y=heat.index,
            customdata=val.values, colorscale=[[0, "#f3b7b7"], [1, "#a8dcb1"]], zmin=0, zmax=1, showscale=False,
            xgap=2, ygap=2, hovertemplate="%{y} · %{x}: %{customdata:,.2f}<extra></extra>",
            text=[[("✓" if z == 1 else "✕" if z == 0 else "") for z in r] for r in heat.values], texttemplate="%{text}"))
        fig_d.update_layout(height=max(300, 26 * len(heat) + 80), margin=dict(l=10, r=10, t=30, b=10),
                            title=f"{kpi_d} · valor diario por celda (verde pasa, rojo no pasa)", yaxis=dict(autorange="reversed"))
        st.plotly_chart(fig_d, width="stretch")

# ------------------------------------------------------------------ referencia
with t_ref:
    st.write(f"Fuente: **{ref_nombre}** · bloque {bloque}. Columna del archivo usada para cada KPI:")
    tabla = kv.referencia_ancha(ref, bloque)
    mapa = kv.mapear_columnas(ref[ref.bloque == bloque], datos)
    tabla.insert(1, "Columna en archivo", tabla["kpi"].map(lambda k: mapa.get(k) or "— no encontrada"))
    st.dataframe(tabla, hide_index=True, width="stretch")
