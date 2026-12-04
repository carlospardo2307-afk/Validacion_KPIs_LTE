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
