"""Dashboard de validación de KPIs LTE.

Cargue el export NPO Monitoring (Nokia) y se compara automáticamente contra KPIs_LTE.xlsx.
Ejecutar:  streamlit run app.py
"""
from __future__ import annotations

from datetime import timedelta
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

import kpi_validator as kv

REF_DEFECTO = Path(__file__).parent / "referencia" / "KPIs_LTE.xlsx"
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


st.set_page_config(page_title="Validación KPIs LTE", page_icon="📶", layout="wide")


@st.cache_data(show_spinner="Leyendo KPIs_LTE…")
def leer_ref(datos: bytes) -> pd.DataFrame:
    return kv.cargar_referencia(datos)


@st.cache_data(show_spinner="Leyendo el archivo de datos… (un export de 10 MB tarda unos segundos)")
def leer_datos(datos: bytes, nombre: str):
    return kv.cargar_mediciones(datos, nombre)


# ------------------------------------------------------------------ barra lateral
with st.sidebar:
    st.header("1 · Archivo a validar")
    f_datos = st.file_uploader("Export NPO Monitoring (.xlsx o .csv)", type=["xlsx", "xlsm", "xls", "csv"])

    st.header("2 · Referencia KPIs_LTE")
    f_ref = st.file_uploader("Otro KPIs_LTE.xlsx (opcional)", type=["xlsx", "xls"],
                             help="Si no carga uno, se usa referencia/KPIs_LTE.xlsx del repositorio.")

try:
    if f_ref is not None:
        ref, ref_nombre = leer_ref(f_ref.getvalue()), f_ref.name
    elif REF_DEFECTO.exists():
        ref, ref_nombre = leer_ref(REF_DEFECTO.read_bytes()), "KPIs_LTE.xlsx (repositorio)"
    else:
        ref, ref_nombre = None, ""
except ValueError as e:
    st.error(f"KPIs_LTE no es válido: {e}")
    st.stop()

st.title("Validación de KPIs LTE")
st.caption("Versión 2026-12-04b · «Gráficas por KPI» estilo Excel (celda, umbral y fecha MOS)")
if ref is None:
    st.warning("No hay referencia: cargue KPIs_LTE.xlsx en la barra lateral o guárdelo en referencia/KPIs_LTE.xlsx.")
    st.stop()

bloques = sorted(ref["bloque"].unique())
with st.sidebar:
    nombres_bloque = {b: f"Bloque {b} — {ref[ref.bloque == b].kpi.nunique()} KPIs" for b in bloques}
    bloque = st.radio("Juego de umbrales", bloques, format_func=nombres_bloque.get,
                      help="KPIs_LTE trae la lista de KPIs repetida con umbrales distintos. "
                           "Bloque 1 = primera tabla del Excel, bloque 2 = segunda.") if len(bloques) > 1 else bloques[0]

if f_datos is None:
    st.info("⬅️ Cargue el archivo exportado del NPO en la barra lateral. Se compara automáticamente contra "
            f"**{ref_nombre}** usando el umbral de la banda de cada celda (L, M, R, T, S).")
    st.subheader(f"Umbrales de referencia · bloque {bloque}")
    st.dataframe(kv.referencia_ancha(ref, bloque), hide_index=True, width="stretch")
    st.stop()

try:
    datos, hoja = leer_datos(f_datos.getvalue(), f_datos.name)
except ValueError as e:
    st.error(f"No se pudo leer {f_datos.name}: {e}")
    st.stop()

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
    sel_bandas = st.multiselect("Banda", bandas, default=bandas)
    agregacion = st.radio("Valor por celda", ["promedio", "peor"],
                          format_func={"promedio": "Promedio del período (Max* usa el máximo)",
                                       "peor": "Peor hora del período"}.get)
    rtwp_madrugada = st.checkbox("RTWP solo de 2 a 4 h", value=True,
                                 help="Criterio de la hoja Graficos: RTWP <= -92 dBm (2 am a 4 am). "
                                      "Las antenas con valor 0 (no instaladas) se ignoran.")

inicio = pd.Timestamp(rango[0])
fin = pd.Timestamp(rango[1]) + pd.Timedelta(days=1)
filtro = datos[datos[kv.COL_SITIO].astype(str).isin(sel_sitios) & datos["Banda"].isin(sel_bandas)]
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
    ["Matriz celda × KPI", "Gráficas por KPI", f"Fallas ({len(fallas)})", "Tendencia horaria", "Evolución diaria", "KPIs_LTE"])

# ------------------------------------------------------------------ matriz
with t_mat:
    por_kpi = (res.assign(f=res.estado.eq("NO PASA")).groupby("kpi")["f"].sum().reindex(orden_kpi))
    fig_k = go.Figure(go.Bar(x=por_kpi.values, y=por_kpi.index, orientation="h", marker_color=ROJO,
                             hovertemplate="%{y}: %{x} celdas no pasan<extra></extra>"))
    fig_k.update_layout(height=max(260, 22 * len(orden_kpi)), margin=dict(l=10, r=10, t=30, b=10),
                        title="Celdas que no pasan, por KPI", yaxis=dict(autorange="reversed"),
                        xaxis=dict(title=None, dtick=1, rangemode="tozero"))

    texto = res.assign(t=[f"{ICONO.get(e, '')} {fmt(v, u, e)}" if pd.notna(v) else ICONO.get(e, "")
                          for e, v, u in zip(res.estado, res.valor, res.umbral)])
    mat_txt = texto.pivot_table(index="celda", columns="kpi", values="t", aggfunc="first").reindex(columns=orden_kpi)
    mat_est = res.pivot_table(index="celda", columns="kpi", values="estado", aggfunc="first").reindex(columns=orden_kpi)
    estilo = mat_txt.style.apply(
        lambda _: mat_est.map(lambda e: f"background-color:{FONDO.get(e, '#f1f1f1')};color:"
                                         f"{ROJO if e == 'NO PASA' else VERDE if e == 'PASA' else GRIS}"), axis=None)
    st.dataframe(estilo, width="stretch", height=min(38 * (len(mat_txt) + 1) + 4, 760))
    st.caption("✓ pasa · ✕ no pasa · – sin datos en el período · ∅ la columna no está en el archivo. "
               "El umbral aplicado depende de la banda de la celda (letra del sufijo: L, M, R, T, S).")
    if por_kpi.sum():
        st.plotly_chart(fig_k, width="stretch")

# ------------------------------------------------------------------ gráficas por KPI
with t_graf:
    celdas_all = sorted(filtro[kv.COL_CELDA].unique())
    def_cel = [fallas["celda"].iloc[0]] if len(fallas) else celdas_all[:1]
    g1, g2, g3 = st.columns([2, 1, 1])
    sel_cel = g1.multiselect("LNCEL name", celdas_all, default=def_cel, max_selections=8,
                             help="Como el filtro de celdas del Excel. Hasta 8 celdas a la vez.")
    fecha_mos = g2.date_input("Fecha MOS (línea roja)", value=inicio.date(), min_value=t_min.date(), max_value=t_max.date(),
                              help="Por defecto, el inicio del período evaluado.")
    rango_g = g3.radio("Eje de tiempo", ["Todo el archivo", "Solo período evaluado"])
    solo_fallas = st.checkbox("Mostrar solo KPIs con fallas", value=False)
    if not sel_cel:
        st.info("Seleccione al menos una celda.")
    else:
        base = filtro[filtro[kv.COL_CELDA].isin(sel_cel)]
        if rango_g == "Solo período evaluado":
            base = base[(base[kv.COL_TIEMPO] >= inicio) & (base[kv.COL_TIEMPO] < fin)]
        r_b = ref[ref.bloque == bloque]
        mapa_g = kv.mapear_columnas(r_b, datos)
        kpis_g = [k for k in orden_kpi if not solo_fallas or k in set(fallas["kpi"])]
        mos = pd.Timestamp(fecha_mos)
        for kpi in kpis_g:
            col = mapa_g.get(kpi)
            r_k = r_b[r_b.kpi == kpi]
            if col is None or r_k.empty:
                continue
            op, uni, kid = r_k.operador.iloc[0], r_k.unidad.iloc[0], r_k.kpi_id.iloc[0]
            bandas_sel = sorted({kv.banda_de_celda(c) for c in sel_cel})
            umb = r_k[r_k.banda.isin(bandas_sel)].groupby("umbral")["banda"].apply(lambda x: ", ".join(x))
            pct = "%" if "%" in uni else ""
            titulo_u = " / ".join(f"{bs} {op} {u:g}{pct}" for u, bs in umb.items()) if len(umb) > 1 else \
                (f"{op} {umb.index[0]:g}{pct}" if len(umb) else "sin umbral")
            fig = go.Figure()
            for i, celda_g in enumerate(sel_cel):
                g = base[base[kv.COL_CELDA] == celda_g].sort_values(kv.COL_TIEMPO)
                y = kv.serie_kpi(g, col, kpi, uni)
                corto = celda_g.rsplit("_", 1)[-1]
                fig.add_trace(go.Scatter(x=g[kv.COL_TIEMPO], y=y, mode="lines", name=f"{corto} - {kpi}",
                                         line=dict(width=2, color=PALETA[i % len(PALETA)]), connectgaps=False,
                                         hovertemplate=f"{celda_g}<br>%{{x|%d/%m/%Y %H:%M}}: %{{y:,.2f}} {uni}<extra></extra>"))
            for u, bs in umb.items():
                etiqueta = (f"{sel_cel[0].rsplit('_', 1)[-1]} - {op} {u:g}" if len(sel_cel) == 1 else f"Banda {bs} - {op} {u:g}")
                fig.add_trace(go.Scatter(x=[base[kv.COL_TIEMPO].min(), base[kv.COL_TIEMPO].max()], y=[u, u], mode="lines",
                                         name=etiqueta, line=dict(color="#6b6b6b", width=1.5, dash="dash"), hoverinfo="skip"))
            if base[kv.COL_TIEMPO].min() <= mos <= base[kv.COL_TIEMPO].max():
                fig.add_shape(type="line", x0=mos, x1=mos, y0=0, y1=1, yref="paper",
                              line=dict(color=ROJO, width=2.5, dash="dash"))
                fig.add_annotation(x=mos, y=1, yref="paper", text="MOS", showarrow=False, yanchor="bottom",
                                   font=dict(color=ROJO, size=11))
            n_ko = int(((res.kpi == kpi) & (res.estado == "NO PASA") & (res.celda.isin(sel_cel))).sum())
            marca = f"   ✕ {n_ko} no pasa" if n_ko else "   ✓ pasa"
            fig.update_layout(
                title=dict(text=f"<b>{kid}-{kpi} ({titulo_u})</b><span style='font-size:12px;color:{ROJO if n_ko else VERDE}'>{marca}</span>",
                           x=0.5, xanchor="center", font=dict(size=15)),
                height=360, margin=dict(l=10, r=10, t=56, b=10), hovermode="x unified",
                yaxis=dict(title=uni, gridcolor="#e4e4e4"),
                xaxis=dict(tickformat="%d/%m/%Y %H:%M", tickangle=-90, nticks=18, gridcolor="#f0f0f0", showline=True, linecolor="#c2c2c2"),
                legend=dict(orientation="v", x=1.01, y=0.5, xanchor="left", font=dict(size=11)),
                plot_bgcolor="white")
            st.plotly_chart(fig, width="stretch", key=f"g_{kid}_{kpi}")
        st.caption("Línea continua: valor horario de cada celda. Línea gris punteada: umbral de KPIs_LTE para su banda. "
                   "Línea roja vertical: fecha MOS. ✓/✕: resultado de la celda en el período evaluado.")

# ------------------------------------------------------------------ fallas
with t_fal:
    if fallas.empty:
        st.success("Ninguna celda está fuera de umbral en el período seleccionado.")
    else:
        vista = fallas[["kpi", "kpi_id", "celda", "banda", "valor", "operador", "umbral", "unidad", "pct_ok", "horas"]]
        st.dataframe(
            vista.sort_values(["kpi", "celda"]), hide_index=True, width="stretch",
            column_config={
                "kpi": "KPI", "kpi_id": "ID", "celda": "Celda", "banda": "Banda",
                "valor": st.column_config.NumberColumn("Valor", format="%.4f"),
                "operador": "Op.", "umbral": st.column_config.NumberColumn("Umbral", format="%.2f"),
                "unidad": "Unidad",
                "pct_ok": st.column_config.ProgressColumn("% horas en umbral", format="%.0f%%", min_value=0, max_value=100),
                "horas": "Horas"})
    meta = {"Archivo": f_datos.name, "Hoja": hoja, "Referencia": ref_nombre, "Bloque de umbrales": bloque,
            "Desde": f"{inicio:%Y-%m-%d}", "Hasta": f"{fin - pd.Timedelta(days=1):%Y-%m-%d}",
            "Valor por celda": agregacion, "RTWP 2-4 h": rtwp_madrugada, "Veredicto": ver,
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
                    f"{fila.operador} {fila.umbral:g} (banda {fila.banda}) · {fila.pct_ok:.0f}% de {fila.horas} horas dentro de umbral"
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
