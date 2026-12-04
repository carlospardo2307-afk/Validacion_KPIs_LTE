"""Lógica de validación de KPIs LTE contra la referencia KPIs_LTE.xlsx.

Separada de la interfaz (app.py) para poder probarla y reutilizarla.
"""
from __future__ import annotations

import io
import operator
import re
from typing import IO

import numpy as np
import pandas as pd

BANDAS = ["L", "M", "R", "T", "S"]
OPERADORES = {
    ">=": operator.ge,
    "<=": operator.le,
    ">": operator.gt,
    "<": operator.lt,
    "=": operator.eq,
    "==": operator.eq,
}
COL_TIEMPO = "Period start time"
COL_SITIO = "LNBTS name"
COL_CELDA = "LNCEL name"
HOJAS_PREFERIDAS = ["Data", "Seguimientos"]


def norm(texto) -> str:
    """Normaliza un nombre de columna/KPI para comparar sin importar espacios ni mayúsculas."""
    return re.sub(r"\s+", " ", str(texto)).strip().lower()


def _a_bytes(archivo: IO | bytes | str) -> bytes | str:
    if isinstance(archivo, (bytes, str)):
        return archivo
    if hasattr(archivo, "getvalue"):
        return archivo.getvalue()
    return archivo.read()


# --------------------------------------------------------------------------- referencia
def cargar_referencia(archivo) -> pd.DataFrame:
    """Lee KPIs_LTE.xlsx y lo devuelve en formato largo.

    Columnas de salida: bloque, orden, kpi, kpi_id, operador, unidad, banda, umbral.
    Si un KPI aparece más de una vez, cada aparición es un bloque distinto
    (bloque 1 = primera tabla, bloque 2 = segunda, ...).
    """
    datos = _a_bytes(archivo)
    fuente = io.BytesIO(datos) if isinstance(datos, bytes) else datos
    df = pd.read_excel(fuente, sheet_name=0)
    cols = {norm(c): c for c in df.columns}

    def col(*nombres):
        for n in nombres:
            for k, original in cols.items():
                if k == n or k.startswith(n):
                    return original
        return None

    c_kpi = col("kpis", "kpi")
    c_op = col("operador", "operator")
    c_uni = col("unidades", "unidad", "unit")
    c_id = col("kpi id", "id")
    if c_kpi is None or c_op is None:
        raise ValueError("KPIs_LTE debe tener las columnas 'Kpis' y 'Operador'.")
    c_bandas = {b: col(f"sectores_{b.lower()}", f"sector_{b.lower()}") for b in BANDAS}
    if not any(c_bandas.values()):
        raise ValueError("KPIs_LTE debe tener columnas Sectores_L, Sectores_M, Sectores_R, Sectores_T, Sectores_S.")

    df = df[df[c_kpi].notna()].copy()
    df["_kpi"] = df[c_kpi].astype(str).str.strip()
    df["bloque"] = df.groupby(df["_kpi"].map(norm)).cumcount() + 1
    df["orden"] = df.groupby("bloque").cumcount()

    filas = []
    for _, r in df.iterrows():
        for b, c in c_bandas.items():
            if c is None:
                continue
            umbral = pd.to_numeric(r[c], errors="coerce")
            filas.append(
                {
                    "bloque": int(r["bloque"]),
                    "orden": int(r["orden"]),
                    "kpi": r["_kpi"],
                    "kpi_id": str(r[c_id]).strip() if c_id and pd.notna(r[c_id]) else "",
                    "operador": str(r[c_op]).strip(),
                    "unidad": str(r[c_uni]).strip() if c_uni and pd.notna(r[c_uni]) else "",
                    "banda": b,
                    "umbral": umbral,
                }
            )
    ref = pd.DataFrame(filas)
    malos = sorted(set(ref.loc[~ref["operador"].isin(OPERADORES), "operador"]))
    if malos:
        raise ValueError(f"Operadores no reconocidos en KPIs_LTE: {malos}")
    return ref


def referencia_ancha(ref: pd.DataFrame, bloque: int) -> pd.DataFrame:
    """Vista tabla (como el Excel original) de un bloque de la referencia."""
    r = ref[ref["bloque"] == bloque]
    t = r.pivot_table(index=["orden", "kpi", "kpi_id", "operador", "unidad"], columns="banda", values="umbral", aggfunc="first")
    t = t.reindex(columns=[b for b in BANDAS if b in t.columns]).reset_index().drop(columns="orden")
    t.columns.name = None
    return t.rename(columns={b: f"Sectores_{b}" for b in BANDAS})


# --------------------------------------------------------------------------- mediciones
def _a_fecha(serie: pd.Series) -> pd.Series:
    if pd.api.types.is_datetime64_any_dtype(serie):
        return serie
    num = pd.to_numeric(serie, errors="coerce")
    if num.notna().mean() > 0.9:  # serial de Excel
        return pd.to_datetime("1899-12-30") + pd.to_timedelta(num, unit="D")
    return pd.to_datetime(serie, errors="coerce", dayfirst=False)


def cargar_mediciones(archivo, nombre: str = "") -> tuple[pd.DataFrame, str]:
    """Lee el export NPO (xlsx/csv). Devuelve (datos, hoja usada).

    Busca la hoja 'Data' (o 'Seguimientos', o la primera que tenga 'LNCEL name'),
    detecta la fila de encabezados y une columnas duplicadas (toma el primer valor no vacío).
    """
    datos = _a_bytes(archivo)
    if nombre.lower().endswith(".csv") or (isinstance(datos, str) and datos.lower().endswith(".csv")):
        fuente = io.BytesIO(datos) if isinstance(datos, bytes) else datos
        crudo = pd.read_csv(fuente, header=None, sep=None, engine="python")
        hoja = "CSV"
    else:
        fuente = io.BytesIO(datos) if isinstance(datos, bytes) else datos
        xl = pd.ExcelFile(fuente)
        hoja = next((h for h in HOJAS_PREFERIDAS if h in xl.sheet_names), None)
        if hoja is None:
            for h in xl.sheet_names:
                cab = xl.parse(h, header=None, nrows=15)
                if cab.map(norm).eq(norm(COL_CELDA)).any().any():
                    hoja = h
                    break
        if hoja is None:
            raise ValueError("No se encontró ninguna hoja con la columna 'LNCEL name'.")
        crudo = xl.parse(hoja, header=None)

    es_cab = crudo.head(30).map(norm).eq(norm(COL_CELDA)).any(axis=1)
    if not es_cab.any():
        raise ValueError(f"La hoja '{hoja}' no tiene la columna 'LNCEL name'.")
    fila = int(es_cab.idxmax())
    nombres = [str(c).strip() if pd.notna(c) else "" for c in crudo.iloc[fila]]
    cuerpo = crudo.iloc[fila + 1 :].reset_index(drop=True)

    columnas: dict[str, pd.Series] = {}
    for i, n in enumerate(nombres):
        if not n:
            continue
        s = cuerpo.iloc[:, i]
        if n in columnas:
            columnas[n] = columnas[n].combine_first(s)
        else:
            columnas[n] = s
    df = pd.DataFrame(columnas)

    req = {norm(COL_TIEMPO): COL_TIEMPO, norm(COL_CELDA): COL_CELDA, norm(COL_SITIO): COL_SITIO}
    df = df.rename(columns={c: req[norm(c)] for c in df.columns if norm(c) in req})
    if COL_TIEMPO not in df:
        raise ValueError("Falta la columna 'Period start time'.")
    df[COL_TIEMPO] = _a_fecha(df[COL_TIEMPO])
    df = df[df[COL_CELDA].notna() & df[COL_TIEMPO].notna()].copy()
    df[COL_CELDA] = df[COL_CELDA].astype(str).str.strip()
    if COL_SITIO not in df:
        df[COL_SITIO] = df[COL_CELDA].str.rsplit("_", n=1).str[0]
    # El export puede repetir una misma celda/hora (p. ej. dos extracciones pegadas): se unen en una sola fila
    # tomando el primer valor no vacío de cada columna, para que ninguna hora cuente doble.
    if df.duplicated([COL_CELDA, COL_TIEMPO]).any():
        df = df.groupby([COL_CELDA, COL_TIEMPO], as_index=False, sort=False).first()
    df["Banda"] = df[COL_CELDA].map(banda_de_celda)
    return df.reset_index(drop=True), hoja


def banda_de_celda(celda: str) -> str:
    """'BOG.Lucero-2_L1' -> 'L'. La banda es la letra inicial del sufijo de la celda."""
    sufijo = str(celda).rsplit("_", 1)[-1]
    return sufijo[:1].upper() if sufijo else ""


def mapear_columnas(ref: pd.DataFrame, datos: pd.DataFrame) -> dict[str, str | None]:
    """KPI de la referencia -> columna del archivo de datos (None si no existe)."""
    por_norma = {norm(c): c for c in datos.columns}
    return {k: por_norma.get(norm(k)) for k in ref["kpi"].unique()}


def es_rtwp(kpi: str, unidad: str = "") -> bool:
    return "rtwp" in norm(kpi) or norm(unidad) == "dbm"


def serie_kpi(datos: pd.DataFrame, columna: str, kpi: str, unidad: str = "") -> pd.Series:
    s = pd.to_numeric(datos[columna], errors="coerce")
    if es_rtwp(kpi, unidad):
        s = s.where(s != 0)  # 0 = antena no instalada / sin muestra
    return s


# --------------------------------------------------------------------------- evaluación
def evaluar(
    datos: pd.DataFrame,
    ref: pd.DataFrame,
    bloque: int,
    inicio: pd.Timestamp,
    fin: pd.Timestamp,
    horas_rtwp: tuple[int, int] | None = (2, 4),
    agregacion: str = "promedio",
) -> pd.DataFrame:
    """Compara cada celda × KPI del período [inicio, fin) contra el umbral de su banda.

    agregacion: 'promedio' (Max* usa el máximo) o 'peor' (peor hora según el operador).
    Estado: PASA / NO PASA / SIN DATOS / SIN UMBRAL / SIN COLUMNA.
    """
    r = ref[ref["bloque"] == bloque]
    mapa = mapear_columnas(r, datos)
    per = datos[(datos[COL_TIEMPO] >= inicio) & (datos[COL_TIEMPO] < fin)]
    filas = []
    kpis = r.drop_duplicates("kpi").sort_values("orden")
    for (sitio, celda, banda), g in per.groupby([COL_SITIO, COL_CELDA, "Banda"], sort=True):
        for _, k in kpis.iterrows():
            fila_u = r[(r["kpi"] == k["kpi"]) & (r["banda"] == banda)]
            umbral = fila_u["umbral"].iloc[0] if len(fila_u) else np.nan
            base = dict(sitio=sitio, celda=celda, banda=banda, kpi=k["kpi"], kpi_id=k["kpi_id"],
                        operador=k["operador"], unidad=k["unidad"], umbral=umbral, orden=k["orden"])
            col = mapa.get(k["kpi"])
            if col is None:
                filas.append({**base, "valor": np.nan, "horas": 0, "horas_ok": 0, "pct_ok": np.nan, "estado": "SIN COLUMNA"})
                continue
            gg = g
            if horas_rtwp and es_rtwp(k["kpi"], k["unidad"]):
                h = gg[COL_TIEMPO].dt.hour
                gg = gg[(h >= horas_rtwp[0]) & (h <= horas_rtwp[1])]
            s = serie_kpi(gg, col, k["kpi"], k["unidad"]).dropna()
            if s.empty:
                filas.append({**base, "valor": np.nan, "horas": 0, "horas_ok": 0, "pct_ok": np.nan, "estado": "SIN DATOS"})
                continue
            op = OPERADORES[k["operador"]]
            if agregacion == "peor":
                valor = s.min() if k["operador"] in (">=", ">") else s.max()
            elif norm(k["kpi"]).startswith("max"):
                valor = s.max()
            else:
                valor = s.mean()
            if pd.isna(umbral):
                ok_h, estado = np.nan, "SIN UMBRAL"
            else:
                ok_h = int(op(s, umbral).sum())
                estado = "PASA" if op(valor, umbral) else "NO PASA"
            filas.append({**base, "valor": valor, "horas": int(s.size), "horas_ok": ok_h,
                          "pct_ok": (100 * ok_h / s.size) if not pd.isna(ok_h) else np.nan, "estado": estado})
    return pd.DataFrame(filas)


def evaluar_por_dia(datos, ref, bloque, kpi, inicio, fin, horas_rtwp=(2, 4)) -> pd.DataFrame:
    """Valor diario por celda de un KPI y si pasa el umbral de su banda."""
    r = ref[(ref["bloque"] == bloque) & (ref["kpi"] == kpi)]
    if r.empty:
        return pd.DataFrame()
    col = mapear_columnas(r, datos).get(kpi)
    if col is None:
        return pd.DataFrame()
    unidad, opn = r["unidad"].iloc[0], r["operador"].iloc[0]
    per = datos[(datos[COL_TIEMPO] >= inicio) & (datos[COL_TIEMPO] < fin)].copy()
    if horas_rtwp and es_rtwp(kpi, unidad):
        h = per[COL_TIEMPO].dt.hour
        per = per[(h >= horas_rtwp[0]) & (h <= horas_rtwp[1])]
    per["_v"] = serie_kpi(per, col, kpi, unidad)
    per["Día"] = per[COL_TIEMPO].dt.normalize()
    fn = "max" if norm(kpi).startswith("max") else "mean"
    d = per.groupby([COL_CELDA, "Banda", "Día"])["_v"].agg(fn).reset_index(name="valor").dropna()
    umb = r.set_index("banda")["umbral"]
    d["umbral"] = d["Banda"].map(umb)
    d["pasa"] = [OPERADORES[opn](v, u) if pd.notna(u) else np.nan for v, u in zip(d["valor"], d["umbral"])]
    return d


def serie_horaria(datos, ref, bloque, kpi, inicio, fin) -> pd.DataFrame:
    """Valores horarios de un KPI por celda en el período: columnas celda, Banda, t, valor."""
    r = ref[(ref["bloque"] == bloque) & (ref["kpi"] == kpi)]
    if r.empty:
        return pd.DataFrame()
    col = mapear_columnas(r, datos).get(kpi)
    if col is None:
        return pd.DataFrame()
    per = datos[(datos[COL_TIEMPO] >= inicio) & (datos[COL_TIEMPO] < fin)]
    out = pd.DataFrame({"celda": per[COL_CELDA], "Banda": per["Banda"], "t": per[COL_TIEMPO],
                        "valor": serie_kpi(per, col, kpi, r["unidad"].iloc[0])})
    return out.dropna(subset=["valor"])


def veredicto(res: pd.DataFrame) -> str:
    evaluados = res[res["estado"].isin(["PASA", "NO PASA"])]
    if evaluados.empty:
        return "SIN DATOS"
    return "NO PASA" if (evaluados["estado"] == "NO PASA").any() else "PASA"


def reporte_excel(res: pd.DataFrame, ref_tabla: pd.DataFrame, meta: dict) -> bytes:
    """Excel con resumen, matriz celda×KPI, fallas, detalle y la referencia usada."""
    buf = io.BytesIO()
    cols = ["sitio", "celda", "banda", "kpi_id", "kpi", "operador", "umbral", "unidad", "valor", "horas", "horas_ok", "pct_ok", "estado"]
    det = res[cols].copy()
    orden = res.drop_duplicates("kpi").sort_values("orden")["kpi"].tolist()
    matriz = res.pivot_table(index="celda", columns="kpi", values="estado", aggfunc="first").reindex(columns=orden)
    valores = res.pivot_table(index="celda", columns="kpi", values="valor", aggfunc="first").reindex(columns=orden)
    with pd.ExcelWriter(buf, engine="openpyxl") as xw:
        pd.DataFrame(list(meta.items()), columns=["Campo", "Valor"]).to_excel(xw, sheet_name="Resumen", index=False)
        matriz.to_excel(xw, sheet_name="Matriz estado")
        valores.round(3).to_excel(xw, sheet_name="Matriz valores")
        det[det["estado"] == "NO PASA"].to_excel(xw, sheet_name="Fallas", index=False)
        det.to_excel(xw, sheet_name="Detalle", index=False)
        ref_tabla.to_excel(xw, sheet_name="KPIs_LTE usado", index=False)
    return buf.getvalue()
