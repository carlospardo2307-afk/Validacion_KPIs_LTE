"""Estilos visuales del dashboard (encabezado con el banner y CSS). Se elige con ESTILO_DEFECTO o ?estilo=A/B/C."""
from __future__ import annotations

import base64
from pathlib import Path

import streamlit as st

_DIR = Path(__file__).parent
# El banner puede estar en assets/ o en la raíz del repositorio (subido sin carpeta)
BANNER = next((p for p in (_DIR / "assets" / "banner_claro.png", _DIR / "banner_claro.png") if p.exists()),
              next(iter(sorted(_DIR.rglob("banner*.png"))), _DIR / "assets" / "banner_claro.png"))
ROJO_CLARO = "#DA291C"
ESTILO_DEFECTO = "B"

_BASE = """
<style>
.block-container {padding-top: 1.2rem;}
header[data-testid="stHeader"] {background: transparent;}
.kpi-banner img {width: 100%; display: block;}
.kpi-titulo {font-weight: 700; margin: 0; line-height: 1.2;}
.kpi-sub {font-size: 0.85rem; opacity: .75;}
</style>
"""

CSS = {
    # A · Corporativo claro: fondo blanco, acentos rojos, tarjetas con borde
    "A": """
<style>
.kpi-banner {border-radius: 10px; overflow: hidden; box-shadow: 0 2px 10px rgba(0,0,0,.08);}
.kpi-titulo {font-size: 2.1rem; color: #262626; border-left: 6px solid #DA291C; padding-left: 14px; margin-top: 14px;}
.kpi-sub {padding-left: 20px;}
section[data-testid="stSidebar"] {background: #f6f6f6; border-right: 3px solid #DA291C;}
section[data-testid="stSidebar"] h2 {color: #DA291C; font-size: 1.05rem; border-bottom: 1px solid #e0e0e0; padding-bottom: 4px;}
div[data-testid="stMetric"] {background: #fff; border: 1px solid #e6e6e6; border-top: 4px solid #DA291C;
  border-radius: 10px; padding: 12px 16px; box-shadow: 0 1px 4px rgba(0,0,0,.05);}
[data-testid="stTab"][aria-selected="true"] p {color: #DA291C; font-weight: 700;}
div[data-baseweb="tab-highlight"] {background-color: #DA291C;}
</style>
""",
    # B · Ejecutivo: barra lateral oscura, franja roja con el título, tarjetas con sombra
    "B": """
<style>
.kpi-banner {border-radius: 0; margin: 0 -1rem;}
.kpi-titulo {font-size: 1.7rem; color: #fff; background: linear-gradient(90deg, #DA291C, #a3140b);
  padding: 12px 20px; border-radius: 0 0 12px 12px; margin: 0 -1rem 6px -1rem;}
.kpi-sub {padding-left: 6px;}
section[data-testid="stSidebar"] {background: #24272b;}
section[data-testid="stSidebar"] [data-testid="stWidgetLabel"] p,
section[data-testid="stSidebar"] [data-testid="stCaptionContainer"],
section[data-testid="stSidebar"] [role="radiogroup"] p,
section[data-testid="stSidebar"] [data-testid="stCheckbox"] p,
section[data-testid="stSidebar"] [data-testid="stSidebarCollapseButton"] * {color: #f1f1f1;}
section[data-testid="stSidebar"] h2 {color: #ff6b5e; font-size: 1.05rem; text-transform: uppercase; letter-spacing: .04em;}
section[data-testid="stSidebar"] [data-testid="stButtonGroup"] button[role="radio"] {background: #fff;}
section[data-testid="stSidebar"] [data-testid="stButtonGroup"] button p {color: #222;}
section[data-testid="stSidebar"] [data-testid="stButtonGroup"] button[aria-checked="true"] {background: #DA291C; border-color: #DA291C;}
section[data-testid="stSidebar"] [data-testid="stButtonGroup"] button[aria-checked="true"] p {color: #fff;}
section[data-testid="stSidebar"] [data-testid="stTooltipIcon"] svg, section[data-testid="stSidebar"] svg.icon {color: #bbb; stroke: #bbb;}
div[data-testid="stMetric"] {background: #fff; border-radius: 12px; padding: 14px 18px;
  box-shadow: 0 4px 14px rgba(0,0,0,.10);}
div[data-testid="stMetricValue"] {color: #DA291C;}
[data-testid="stTab"] {background: #f2f2f2; border-radius: 8px 8px 0 0; padding: 6px 14px !important; margin-right: 4px;}
[data-testid="stTab"][aria-selected="true"] {background: #DA291C;}
[data-testid="stTab"][aria-selected="true"] p {color: #fff; font-weight: 700;}
div[data-baseweb="tab-highlight"] {background-color: #DA291C;}
</style>
""",
    # C · Moderno minimalista: fondo gris claro, tarjetas blancas redondeadas, pestañas tipo píldora
    "C": """
<style>
.stApp {background: #f3f4f6;}
.kpi-banner {border-radius: 16px; overflow: hidden;}
.kpi-titulo {font-size: 1.9rem; color: #1f2937; margin-top: 12px;}
.kpi-titulo span {color: #DA291C;}
section[data-testid="stSidebar"] {background: #fff; box-shadow: 2px 0 12px rgba(0,0,0,.06);}
section[data-testid="stSidebar"] h2 {font-size: 1rem; color: #1f2937;}
section[data-testid="stSidebar"] h2::before {content: ""; display: inline-block; width: 8px; height: 8px;
  border-radius: 50%; background: #DA291C; margin-right: 8px; vertical-align: middle;}
div[data-testid="stMetric"] {background: #fff; border-radius: 16px; padding: 14px 18px; box-shadow: 0 1px 3px rgba(0,0,0,.08);}
[role="tablist"] {gap: 6px;}
[data-testid="stTab"] {background: #fff; border-radius: 999px; padding: 6px 16px !important; border: 1px solid #e5e7eb;}
[data-testid="stTab"][aria-selected="true"] {background: #DA291C; border-color: #DA291C;}
[data-testid="stTab"][aria-selected="true"] p {color: #fff; font-weight: 600;}
div[data-baseweb="tab-highlight"], div[data-baseweb="tab-border"] {display: none;}
</style>
""",
}


def elegir_estilo() -> str:
    e = str(st.query_params.get("estilo", ESTILO_DEFECTO)).upper()
    return e if e in CSS else ESTILO_DEFECTO


def encabezado(titulo: str, subtitulo: str, estilo: str) -> None:
    """Banner corporativo + título, con el CSS del estilo elegido."""
    st.markdown(_BASE + CSS[estilo], unsafe_allow_html=True)
    if BANNER.exists():
        b64 = base64.b64encode(BANNER.read_bytes()).decode()
        st.markdown(f"<div class='kpi-banner'><img src='data:image/png;base64,{b64}' alt='banner'></div>",
                    unsafe_allow_html=True)
    if estilo == "C":
        partes = titulo.split(" ", 3)
        titulo = " ".join(partes[:3]) + (f" <span>{partes[3]}</span>" if len(partes) > 3 else "")
    st.markdown(f"<div class='kpi-titulo'>{titulo}</div><div class='kpi-sub'>{subtitulo}</div>", unsafe_allow_html=True)
