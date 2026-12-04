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
# Nombre de la columna de celda / sitio en el export NetAct según la tecnología
CELDA_POR_TEC = {"LNCEL name": "LTE", "WCEL name": "UMTS", "NRCEL name": "5G", "NRCELL name": "5G"}
SITIO_ALTERNATIVOS = ["LNBTS name", "WBTS name", "NRBTS name", "MRBTS name", "RNC name"]
# Reportes de otro formato (p. ej. 'Report_002_On_Air_3G_..._sector_name_hour'): columna 'Cell' + 'Date'
CELDA_GENERICAS = ["Cell", "Cell name", "Sector", "Sector name", "Celda"]
TIEMPO_ALTERNATIVOS = ["Period start time", "Date", "Fecha", "Time", "Start time", "Datetime", "Fecha hora"]
# Prefijo del KPI ID en los encabezados -> tecnología (para reportes con columna de celda genérica)
TEC_POR_PREFIJO = {"rnc_": "UMTS", "lte_": "LTE", "nr_": "5G"}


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
    """Lee un archivo de umbrales (KPIs_LTE, KPIs_UMTS, KPIs_5G) y lo devuelve en formato largo.

    Columnas de salida: bloque, orden, kpi, columna, kpi_id, operador, unidad, tipo, banda, umbral.
      - kpi: nombre único dentro del bloque (si un nombre se repite se le agrega el KPI ID).
      - columna: nombre del KPI tal como debe aparecer en el export de datos.
      - tipo/banda: de qué depende el umbral:
          'banda'     -> Sectores_L, Sectores_M, ... (LTE: letra del sufijo de la celda)
          'escenario' -> Escenario_Urbano, Escenario_Rural (UMTS: lo elige el usuario)
          'unico'     -> una sola columna Umbral (5G), banda = 'Todas'
    Bloques: la lista de KPIs puede venir repetida con otros umbrales; un bloque nuevo empieza cada vez
    que reaparece el primer KPI del archivo.
    """
    datos = _a_bytes(archivo)
    fuente = io.BytesIO(datos) if isinstance(datos, bytes) else datos
    return procesar_referencia(pd.read_excel(fuente, sheet_name=0, header=None))


def cargar_referencia_tabla(filas: list[list]) -> pd.DataFrame:
    """Igual que cargar_referencia, pero desde una tabla en memoria (encabezado + filas), p. ej. umbrales_defecto.py."""
    return procesar_referencia(pd.DataFrame(filas))


def procesar_referencia(crudo: pd.DataFrame) -> pd.DataFrame:
    """Convierte la hoja de umbrales leída sin encabezado (header=None) al formato largo."""
    es_cab = crudo.head(30).map(norm).isin({"operador", "operator"}).any(axis=1)
    if not es_cab.any():
        raise ValueError("No se encontró la fila de encabezados (debe tener la columna 'Operador').")
    f_cab = int(es_cab.idxmax())
    df = crudo.iloc[f_cab + 1:].copy()
    df.columns = [str(c).strip() if pd.notna(c) else f"_vacia{i}" for i, c in enumerate(crudo.iloc[f_cab])]
    df = df.loc[:, [not c.startswith("_vacia") for c in df.columns]]
    cols = {norm(c): c for c in df.columns}

    def col(*nombres):
        for n in nombres:
            for k, original in cols.items():
                if k == n or k.startswith(n):
                    return original
        return None

    c_kpi = col("kpis", "kpi name", "kpi nombre", "kpi")
    c_op = col("operador", "operator")
    c_uni = col("unidades", "unidad", "unit")
    c_id = col("kpi id", "id")
    if c_kpi is None or c_op is None:
        raise ValueError("El archivo de umbrales debe tener las columnas 'Kpis' (o 'KPI NAME') y 'Operador'.")

    umbrales: dict[str, str] = {}
    tipo = None
    for k, original in cols.items():
        m = re.match(r"^(sectores?|escenarios?)[_ ]+(.+)$", k)
        if m:
            tipo = "banda" if m.group(1).startswith("sector") else "escenario"
            clave = m.group(2).strip()
            umbrales[clave.upper() if tipo == "banda" else clave.capitalize()] = original
    if not umbrales:
        c_u = col("umbral", "threshold")
        if c_u is None:
            raise ValueError("No se encontraron columnas de umbral (Sectores_X, Escenario_X o Umbral).")
        tipo, umbrales = "unico", {"Todas": c_u}

    df = df[df[c_kpi].notna() & df[c_kpi].astype(str).str.strip().ne("")].copy()
    df["_kpi"] = df[c_kpi].astype(str).str.strip()
    primero = norm(df["_kpi"].iloc[0])
    df["bloque"] = df["_kpi"].map(norm).eq(primero).cumsum()
    df["orden"] = df.groupby("bloque").cumcount()
    df["_id"] = df[c_id].map(lambda x: str(x).strip() if pd.notna(x) else "") if c_id else ""
    rep = df.groupby(["bloque", df["_kpi"].map(norm)])["_kpi"].transform("size") > 1
    df["_label"] = np.where(rep, df["_kpi"] + " [" + df["_id"].where(df["_id"] != "", df["orden"].astype(str)) + "]", df["_kpi"])

    filas = []
    for _, r in df.iterrows():
        for clave, c in umbrales.items():
            filas.append({
                "bloque": int(r["bloque"]), "orden": int(r["orden"]), "kpi": r["_label"], "columna": r["_kpi"],
                "kpi_id": r["_id"], "operador": str(r[c_op]).strip(),
                "unidad": str(r[c_uni]).strip() if c_uni and pd.notna(r[c_uni]) else "",
                "tipo": tipo, "banda": clave, "umbral": pd.to_numeric(r[c], errors="coerce"),
            })
    ref = pd.DataFrame(filas)
    malos = sorted(set(ref.loc[~ref["operador"].isin(OPERADORES), "operador"]))
    if malos:
        raise ValueError(f"Operadores no reconocidos en el archivo de umbrales: {malos}")
    return ref


def tipo_referencia(ref: pd.DataFrame) -> str:
    return str(ref["tipo"].iloc[0]) if "tipo" in ref and len(ref) else "banda"


def claves_referencia(ref: pd.DataFrame) -> list[str]:
    """Columnas de umbral en el orden del archivo (p. ej. L, M, R, T, S o Urbano, Rural)."""
    return list(dict.fromkeys(ref["banda"]))


def referencia_ancha(ref: pd.DataFrame, bloque: int) -> pd.DataFrame:
    """Vista tabla (como el Excel original) de un bloque de la referencia."""
    r = ref[ref["bloque"] == bloque]
    claves = claves_referencia(r)
    base = r.drop_duplicates("orden")[["orden", "kpi", "kpi_id", "operador", "unidad"]].set_index("orden")
    piv = r.pivot(index="orden", columns="banda", values="umbral").reindex(columns=claves)
    t = base.join(piv).sort_index().reset_index(drop=True)
    t.columns.name = None
    prefijo = {"banda": "Sectores_", "escenario": "Escenario_", "unico": ""}[tipo_referencia(r)]
    return t.rename(columns={c: ("Umbral" if prefijo == "" else f"{prefijo}{c}") for c in claves})


# --------------------------------------------------------------------------- mediciones
def _a_fecha(serie: pd.Series) -> pd.Series:
    if pd.api.types.is_datetime64_any_dtype(serie):
        return serie
    num = pd.to_numeric(serie, errors="coerce")
    if num.notna().mean() > 0.9:  # serial de Excel
        return pd.to_datetime("1899-12-30") + pd.to_timedelta(num, unit="D")
    txt = serie.astype(str).str.strip()
    partes = txt.str.extract(r"^(\d{1,2})[/-](\d{1,2})[/-]\d{4}").astype(float)
    # dd/mm/aaaa si algún primer número pasa de 12 (o ninguno del segundo lo hace)
    dia_primero = bool((partes[0] > 12).any() or not (partes[1] > 12).any()) if partes.notna().any().any() else False
    return pd.to_datetime(txt, errors="coerce", dayfirst=dia_primero, format="mixed")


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
        hoja = next((h for p in HOJAS_PREFERIDAS for h in xl.sheet_names if norm(h) == norm(p)), None)
        if hoja is None:
            for h in xl.sheet_names:
                cab = xl.parse(h, header=None, nrows=15)
                if cab.map(norm).isin(_CELDAS_N).any().any():
                    hoja = h
                    break
        if hoja is None:
            raise ValueError("No se encontró ninguna hoja con columna de celda (LNCEL name, WCEL name, NRCEL name o Cell).")
        crudo = xl.parse(hoja, header=None)

    es_cab = crudo.head(30).map(norm).isin(_CELDAS_N).any(axis=1)
    if not es_cab.any():
        raise ValueError(f"La hoja '{hoja}' no tiene columna de celda (LNCEL name, WCEL name, NRCEL name o Cell).")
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

    col_celda = next((c for c in df.columns if norm(c) in _CELDAS_TEC_N), None) or \
        next(c for c in df.columns if norm(c) in _CELDAS_N)
    tec_celda = next((v for k, v in CELDA_POR_TEC.items() if norm(k) == norm(col_celda)), None)
    tecnologia = tec_celda or _tec_por_encabezados(df.columns)
    col_sitio = next((c for a in SITIO_ALTERNATIVOS for c in df.columns if norm(c) == norm(a)), None)
    col_t = next((c for a in TIEMPO_ALTERNATIVOS for c in df.columns if norm(c) == norm(a)), None)
    if col_t is None:
        raise ValueError("Falta la columna de fecha/hora ('Period start time' o 'Date').")
    df = df.rename(columns={col_t: COL_TIEMPO, col_celda: COL_CELDA, **({col_sitio: COL_SITIO} if col_sitio else {})})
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
    df = df.reset_index(drop=True)
    df.attrs["tecnologia"] = tecnologia
    df.attrs["columna_celda"] = col_celda
    return df, hoja


_CELDAS_TEC_N = {norm(c) for c in CELDA_POR_TEC}
_CELDAS_N = _CELDAS_TEC_N | {norm(c) for c in CELDA_GENERICAS}


def _tec_por_encabezados(columnas) -> str | None:
    """Tecnología según el prefijo de KPI ID más frecuente en los encabezados (RNC_ → UMTS, LTE_ → LTE, NR_ → 5G)."""
    cuenta = {}
    for c in columnas:
        for pre, tec in TEC_POR_PREFIJO.items():
            if norm(c).startswith(pre):
                cuenta[tec] = cuenta.get(tec, 0) + 1
    return max(cuenta, key=cuenta.get) if cuenta else None


def banda_de_celda(celda: str) -> str:
    """'BOG.Lucero-2_L1' -> 'L'. La banda es la letra inicial del sufijo de la celda."""
    sufijo = str(celda).rsplit("_", 1)[-1]
    return sufijo[:1].upper() if sufijo else ""


def mapear_columnas(ref: pd.DataFrame, datos: pd.DataFrame) -> dict[str, str | None]:
    """KPI de la referencia -> columna del archivo de datos (None si no existe)."""
    por_norma = {norm(c): c for c in datos.columns}
    out = {}
    for _, r in ref.drop_duplicates("kpi").iterrows():
        nombre = r["columna"] if "columna" in r else r["kpi"]
        c = por_norma.get(norm(nombre))
        if c is None and r.get("kpi_id"):  # respaldo: encabezado que contiene el KPI ID (p. ej. 'RNC_183c ...')
            kid = norm(r["kpi_id"])
            c = next((orig for n, orig in por_norma.items() if re.search(rf"(^|[^a-z0-9]){re.escape(kid)}([^a-z0-9]|$)", n)), None)
        if c is None and r.get("kpi_id"):  # otra versión del mismo KPI (RNC_931c en el reporte vs RNC_931d en umbrales)
            m = re.match(r"([a-z0-9]+_\d+)[a-z]*$", norm(r["kpi_id"]))
            if m:
                cand = [orig for n, orig in por_norma.items()
                        if re.search(rf"(^|[^a-z0-9]){re.escape(m.group(1))}[a-z]*([^a-z0-9]|$)", n)]
                c = cand[0] if len(cand) == 1 else None
        out[r["kpi"]] = c
    return out


def asignar_criterio(datos: pd.DataFrame, ref: pd.DataFrame, escenario: str | None = None) -> pd.DataFrame:
    """Columna 'Criterio' = clave de umbral de cada fila: la banda (LTE), el escenario elegido (UMTS) o 'Todas' (5G)."""
    d = datos.copy()
    t = tipo_referencia(ref)
    if t == "banda":
        d["Criterio"] = d["Banda"]
    elif t == "escenario":
        d["Criterio"] = escenario or claves_referencia(ref)[0]
    else:
        d["Criterio"] = "Todas"
    return d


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
    agregacion: str = "peor",
) -> pd.DataFrame:
    """Compara cada celda × KPI del período [inicio, fin) contra el umbral de su banda.

    agregacion: 'peor' (valor real de la peor hora del informe, por defecto) o
    'promedio' (promedio del período; Max* usa el máximo).
    Siempre devuelve también la peor hora real (peor_valor, peor_hora) y las horas fuera de umbral.
    Estado: PASA / NO PASA / SIN DATOS / SIN UMBRAL / SIN COLUMNA.
    """
    r = ref[ref["bloque"] == bloque]
    mapa = mapear_columnas(r, datos)
    per = datos[(datos[COL_TIEMPO] >= inicio) & (datos[COL_TIEMPO] < fin)]
    filas = []
    kpis = r.drop_duplicates("kpi").sort_values("orden")
    crit = "Criterio" if "Criterio" in per.columns else "Banda"
    for (sitio, celda, banda), g in per.groupby([COL_SITIO, COL_CELDA, crit], sort=True):
        for _, k in kpis.iterrows():
            fila_u = r[(r["kpi"] == k["kpi"]) & (r["banda"] == banda)]
            umbral = fila_u["umbral"].iloc[0] if len(fila_u) else np.nan
            base = dict(sitio=sitio, celda=celda, banda=banda, kpi=k["kpi"], kpi_id=k["kpi_id"],
                        operador=k["operador"], unidad=k["unidad"], umbral=umbral, orden=k["orden"])
            col = mapa.get(k["kpi"])
            if col is None:
                filas.append({**base, "valor": np.nan, "horas": 0, "horas_ok": 0, "pct_ok": np.nan, "horas_fuera": 0,
                              "peor_valor": np.nan, "peor_hora": pd.NaT, "estado": "SIN COLUMNA"})
                continue
            gg = g
            if horas_rtwp and es_rtwp(k["kpi"], k["unidad"]):
                h = gg[COL_TIEMPO].dt.hour
                gg = gg[(h >= horas_rtwp[0]) & (h <= horas_rtwp[1])]
            s = serie_kpi(gg, col, k["kpi"], k["unidad"]).dropna()
            if s.empty:
                filas.append({**base, "valor": np.nan, "horas": 0, "horas_ok": 0, "pct_ok": np.nan, "horas_fuera": 0,
                              "peor_valor": np.nan, "peor_hora": pd.NaT, "estado": "SIN DATOS"})
                continue
            op = OPERADORES[k["operador"]]
            i_peor = s.idxmin() if k["operador"] in (">=", ">") else s.idxmax()
            peor_valor, peor_hora = s.loc[i_peor], gg.loc[i_peor, COL_TIEMPO]
            if norm(k["kpi"]).startswith("max"):  # Max*: el pico del período (en la madrugada siempre es bajo)
                valor = s.max()
            elif agregacion == "peor":
                valor = peor_valor
            else:
                valor = s.mean()
            if pd.isna(umbral):
                ok_h, estado = np.nan, "SIN UMBRAL"
            else:
                ok_h = int(op(s, umbral).sum())
                estado = "PASA" if op(valor, umbral) else "NO PASA"
            filas.append({**base, "valor": valor, "horas": int(s.size), "horas_ok": ok_h,
                          "pct_ok": (100 * ok_h / s.size) if not pd.isna(ok_h) else np.nan,
                          "horas_fuera": (int(s.size) - ok_h) if not pd.isna(ok_h) else 0,
                          "peor_valor": peor_valor, "peor_hora": peor_hora, "estado": estado})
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
    crit = "Criterio" if "Criterio" in per.columns else "Banda"
    d = per.groupby([COL_CELDA, crit, "Día"])["_v"].agg(fn).reset_index(name="valor").dropna().rename(columns={crit: "Banda"})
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
    crit = "Criterio" if "Criterio" in per.columns else "Banda"
    out = pd.DataFrame({"celda": per[COL_CELDA], "Banda": per[crit], "t": per[COL_TIEMPO],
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
    cols = ["sitio", "celda", "banda", "kpi_id", "kpi", "operador", "umbral", "unidad", "valor", "peor_valor", "peor_hora", "horas", "horas_ok", "horas_fuera", "pct_ok", "estado"]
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
