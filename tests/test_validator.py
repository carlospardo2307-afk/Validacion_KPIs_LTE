import io
import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import kpi_validator as kv  # noqa: E402

REF = Path(__file__).resolve().parents[1] / "referencia" / "KPIs_LTE.xlsx"
pytestmark = pytest.mark.skipif(not REF.exists(), reason="falta referencia/KPIs_LTE.xlsx")


def _datos():
    t = pd.date_range("2026-11-01", periods=48, freq="h")
    filas = []
    for celda, cqi, rtwp in [("SITIO-1_L1", 7.5, -95.0), ("SITIO-1_R1", 7.5, -88.0)]:
        for x in t:
            filas.append({"Period start time": x, "LNBTS name": "SITIO-1", "LNCEL name": celda,
                          "Average CQI": cqi, "AVG_RTWP_RX_ANT_1 (M8005C306)": rtwp,
                          "AVG_RTWP_RX_ANT_3 (M8005C308)": 0})
    buf = io.BytesIO()
    pd.DataFrame(filas).to_excel(buf, sheet_name="Data", index=False)
    return buf.getvalue()


def test_referencia_dos_bloques():
    ref = kv.cargar_referencia(REF.read_bytes())
    assert set(ref.bloque) == {1, 2}
    cqi = ref[(ref.bloque == 1) & (ref.kpi == "Average CQI")].set_index("banda").umbral
    assert cqi["L"] == 7 and cqi["R"] == 8


def test_banda():
    assert kv.banda_de_celda("BOG.Lucero-2_M3") == "M"


def test_evaluacion_por_banda_y_rtwp():
    ref = kv.cargar_referencia(REF.read_bytes())
    datos, hoja = kv.cargar_mediciones(_datos(), "x.xlsx")
    assert hoja == "Data"
    res = kv.evaluar(datos, ref, 1, pd.Timestamp("2026-11-01"), pd.Timestamp("2026-11-03")).set_index(["celda", "kpi"])
    # CQI 7.5 pasa en banda L (>=7) pero no en banda R (>=8)
    assert res.loc[("SITIO-1_L1", "Average CQI"), "estado"] == "PASA"
    assert res.loc[("SITIO-1_R1", "Average CQI"), "estado"] == "NO PASA"
    assert res.loc[("SITIO-1_R1", "AVG_RTWP_RX_ANT_1 (M8005C306)"), "estado"] == "NO PASA"
    # antena en 0 = no instalada -> sin datos, no falla
    assert res.loc[("SITIO-1_L1", "AVG_RTWP_RX_ANT_3 (M8005C308)"), "estado"] == "SIN DATOS"
    assert res.loc[("SITIO-1_L1", "Data RB stp SR"), "estado"] == "SIN COLUMNA"


def test_horas_duplicadas_se_unen():
    filas = [{"Period start time": pd.Timestamp("2026-11-01 01:00"), "LNBTS name": "S", "LNCEL name": "S_L1", "Average CQI": None, "RACH Stp Completion SR": 99},
             {"Period start time": pd.Timestamp("2026-11-01 01:00"), "LNBTS name": "S", "LNCEL name": "S_L1", "Average CQI": 9.0, "RACH Stp Completion SR": 99}]
    buf = io.BytesIO()
    pd.DataFrame(filas).to_excel(buf, sheet_name="Data", index=False)
    datos, _ = kv.cargar_mediciones(buf.getvalue(), "x.xlsx")
    assert len(datos) == 1 and datos["Average CQI"].iloc[0] == 9.0


def _export(col_celda, col_sitio, celdas, kpis):
    t = pd.date_range("2026-11-01", periods=24, freq="h")
    filas = [{"Period start time": x, col_sitio: "SITIO", col_celda: c, **kpis[c]} for c in celdas for x in t]
    buf = io.BytesIO()
    pd.DataFrame(filas).to_excel(buf, sheet_name="Data", index=False)
    return buf.getvalue()


def test_umts_escenario():
    ref = kv.cargar_referencia((REF.parent / "KPIs_UMTS.xlsx").read_bytes())
    assert kv.tipo_referencia(ref) == "escenario" and kv.claves_referencia(ref) == ["Urbano", "Rural"]
    datos, _ = kv.cargar_mediciones(_export("WCEL name", "WBTS name", ["W1"], {"W1": {"CSSR All": 96.0}}), "x.xlsx")
    assert datos.attrs["tecnologia"] == "UMTS"
    ini, fin = pd.Timestamp("2026-11-01"), pd.Timestamp("2026-11-02")
    urb = kv.evaluar(kv.asignar_criterio(datos, ref, "Urbano"), ref, 1, ini, fin).set_index("kpi")
    rur = kv.evaluar(kv.asignar_criterio(datos, ref, "Rural"), ref, 1, ini, fin).set_index("kpi")
    assert urb.loc["CSSR All", "estado"] == "NO PASA"   # urbano >= 97
    assert rur.loc["CSSR All", "estado"] == "PASA"      # rural >= 95


def test_5g_umbral_unico():
    ref = kv.cargar_referencia((REF.parent / "KPIs_5G.xlsx").read_bytes())
    assert kv.tipo_referencia(ref) == "unico" and set(ref.bloque) == {1}
    datos, _ = kv.cargar_mediciones(_export("NRCEL name", "NRBTS name", ["N1"], {"N1": {"Act RACH stp SR": 96.0}}), "x.xlsx")
    assert datos.attrs["tecnologia"] == "5G"
    res = kv.evaluar(kv.asignar_criterio(datos, ref), ref, 1, pd.Timestamp("2026-11-01"), pd.Timestamp("2026-11-02"))
    assert res.set_index("kpi").loc["Act RACH stp SR", "estado"] == "PASA"  # >= 95


def test_reporte_generico_cell_date():
    """Reporte 'Report_002_On_Air_3G_..._sector_name_hour': columnas Cell + Date (dd/mm/aaaa) y encabezados con KPI ID."""
    import io
    filas = [{"Cell": "BOG.X_U1", "Date": f"{d:02d}/10/2026 {h:02d}:00",
              "RNC_183c. Cell Availability (%)": 100.0 if (d, h) != (13, 5) else 98.0,
              "RNC_931c. HSUPA MAC-es data volume at RNC (Mbit)": 5.0}
             for d in (12, 13) for h in range(24)]
    buf = io.BytesIO()
    with pd.ExcelWriter(buf) as xw:
        pd.DataFrame(filas).to_excel(xw, sheet_name="DATA", index=False)
    datos, hoja = kv.cargar_mediciones(buf.getvalue(), "r.xlsx")
    assert hoja == "DATA" and datos.attrs["tecnologia"] == "UMTS"
    assert datos[kv.COL_TIEMPO].min() == pd.Timestamp("2026-10-12")  # 12/10 = 12 de octubre, no 10 de diciembre
    assert datos[kv.COL_SITIO].iloc[0] == "BOG.X"
    ref = kv.cargar_referencia_tabla([
        ["Kpis", "Operador", "Unidades", "Escenario_Urbano", "Escenario_Rural", "KPI ID"],
        ["Cell Availability", ">=", "[%]", 99, 99, "RNC_183c"],
        ["HSUPA MAC-es DV at RNC", ">=", "Mbit", 1, 1, "RNC_931d"],
    ])
    m = kv.mapear_columnas(ref, datos)
    assert m["HSUPA MAC-es DV at RNC"].startswith("RNC_931c")  # otra versión del mismo KPI
    res = kv.evaluar(kv.asignar_criterio(datos, ref, "Urbano"), ref, 1, pd.Timestamp("2026-10-12"), pd.Timestamp("2026-10-14"))
    ca = res[res.kpi == "Cell Availability"].iloc[0]
    assert ca.estado == "NO PASA" and ca.peor_hora == pd.Timestamp("2026-10-13 05:00") and ca.horas_fuera == 1
