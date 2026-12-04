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
        src = "data:image/png;base64," + base64.b64encode(BANNER.read_bytes()).decode()
    else:  # copia incluida en el código: el banner sale aunque no se suba el .png
        src = "data:image/jpeg;base64," + BANNER_JPG_B64
    st.markdown(f"<div class='kpi-banner'><img src='{src}' alt='banner'></div>", unsafe_allow_html=True)
    if estilo == "C":
        partes = titulo.split(" ", 3)
        titulo = " ".join(partes[:3]) + (f" <span>{partes[3]}</span>" if len(partes) > 3 else "")
    st.markdown(f"<div class='kpi-titulo'>{titulo}</div><div class='kpi-sub'>{subtitulo}</div>", unsafe_allow_html=True)


# Banner corporativo (JPEG en base64) usado si no se encuentra banner_claro.png
BANNER_JPG_B64 = (
    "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"
    "12Ts/NKb9aMvC6+9eTonJLloudnaHeh+zshZ+a5Q6R705jodZ+c5N+tGOF1968nR9UZLnI2i3oRnsfaez1rlB20e9MHLY2180pv1oy8Lr715Ok"
    "I5rmw2j3p89jbUfilT6Rb0fufa+aU360Y4VX3rydHOmSXJc56Q70o/U+080qJ2j3p8tjbU/ilR31oxwut/vXk6QOpM5LmvSTep9zLXzSjpJvU+"
    "5tr5pWleWjCyqrvXk6TxDqQua9It6n3NtPNKY2j3q/c2081ylWIWjLwurvXk6Shc16R71fubaea5MbR71eextp5pUV9P2ZnhVfevJ0mUpC5s7a"
    "PemP7GWvnFR6R71PuZa+aVvfrRmuFV968nS5RmVzdu0W9E/a2Nt/NKn0i3nDTY6280rjeI/hmXlVXevJ0aDGSWhXNn7T71R9nYq1P4pUG7Tb1X"
    "fa2LtR+MVVfWjKsqr7l5OmSkc1zfpDvT5bHWvmlPpDvTj9TbXzSt79aMPK6u9eTo+fNA1XODtHvT5bG2nvqlQdtHvXGmxdp5zlxvELRjhVXevJ"
    "0yQormfSXev9y7TznKQ2k3qRnsZa+aVqm+tGXhVXevJ0qUozXOBtFvSOuxlr5xWQbRbzyM9j7Yfilad9aMcLr715OiDJC5y7aLeiNNjbU/ilR6"
    "S70wP1LtfNK4viP4Zl5VX3rydHlMaLmh2m3q/cu180pjaTepz2MtfNK5leUdGaWVVdy8nSZzUgubN2i3pc9jLUfilT6R70PubbD8UrFWIS9mZe"
    "V1d68nRwlz0XN3bS70h9nY22P4pUDtPvV+5Vr5xWab60ZVlVfevJ0ue5ErmnSXesddi7XzijpLvVn9S7XziuR31oy8Jr715OlzJTXNOku9T7l2"
    "vnFA2m3qfcu180rG/WjJwmvvXk6WiVzPpNvS+5dt5pTG0m9Of1MtvNK0r60ZVlNfevJ0tP3Lmw2k3oc9jrbzSk7abekPs7F2vmlR31ozLymvvX"
    "k6SmFzPpPvTOuxdsPxSn0l3pfcy280pv1oyrKa+9eTpSYlc06S70/uZbeaVIbSb0vubbD8UpvloxwqvvXk6VmnGS5qNpd6P3OtvNKfSbeeR+pt"
    "v5pUV9aMcLr7l5OkSVJc0O029DlsdbeaVEbT709Ohlr5xV360Y4VX3LydMkIlc1G0u9L7m23mlI7S70+Wxtt5pTfrRk4VX3rydLlNczG029Oc9"
    "jLbzSmdpd6XLY2280pv1oy8Jr715OmTmnK5gdpt6g/sZbH8UoG0+9X7l2vnFN+tGOE1968nT+JEyuXnajet9zLXzin0o3q/cy284qLELRjhVfe"
    "vJ09C5f0n3q/cy284p9J96/3MtfOKu/WjHCa+9eTp6YMLmHSfet9zLXzijpPvV+5lr5xUd9aMcJud68nUJBSkLmQ2m3px9bY22H4xQ7aXejGWx"
    "9uT/FKLELRjhNfevJ02U1y07Ub1gctiraP4xT6U71vuXbecVd+tGOEV968nUU57ly7pRvWIy2LtvOKXSjeuNdi7Xzip8QtGOEV968nUgJTgwuV"
    "u2r3sAfV2KtvOKx9Ld7c/qRbR/GKb9aDhFzvXk6uZTXK27Vb2CM9i7bzimdqt7I02KtT+MVPiEvZjhFfevJ1LNMaLlY2q3sHXYm1H4xUjtTvXj"
    "9S7XzinxH8McJr715OpIXLRtTvX+5lr5xTG0+9b7nWvnFXfrRk4TX3rydRgFGi5d0o3rjMbG2nnFI7Ub2PuZaecU+IWjLwm53rydTCOa5YNqN6"
    "/PYy184qQ2p3rT+plr5xV360YeVV968nUpQuWnanesB+plt5xUele9f7l23nOWd+tGZWVV9y8nVE8upcsG1W9bnsZbD8Ypjanep9zbbzirv1oy"
    "8Kud68nU0LlvSnep9zbbzionavesNNjLY/jFTfrQcJud68nUwc0SJXK+le9jlsVa+cUulW9j7l2vnFVX1oyrKrnevJ1bVLTkuUdK97X3KtvOKf"
    "Sze19yrbzijvrRl4TX3rydXTC5N0s3tfcq284pHa3e3y2JtfOKm/WjHCa+9eTrKCuTdLN7p/sTaec5PpXvc57FWnnOWt+tGOE1968nWQnkSuUN"
    "2r3s89i7Xzipjazetz2MtR+MVnfrQzwq53LydUQRK5S7a7euPs7FWx/GKx9L97R/sTa+cUV5aGuFXO5eTrMIEHVcm6Wb2/uVa+c5LpZvd+5Vp5"
    "zk360Y4TX3rydaI6kQuS9Ld7nPYq185yfSve59yrXznKb9aDhNfcvJ1jNMLlA2r3t/cq085yOle9n7lWvnOV360JwmvvXk6uZTXJulm9of2Ktf"
    "OcmNq97J/sXa+c5N8tBwmvuXk6whcp6Vb2PuZa+cUdKt7H3MtfOKb9aMvCrnevJ1WEQuUnarezP6mWnnFLpXva+5dp5xTfLRjhVfevJ1eE8u5c"
    "oG1e9nnsXaecUdKt7XLYu085yb9aMcJr715OqmJQuU9Kd7f3MtPOcpDarevz2MtfOKb9aMcKr715OqJ8lyrpVvX5bGW3nFHSreyP7F2vnFN+tG"
    "ThVfevJ1RIjNcs6V72Z/Uu284o6V72fuXa+cUV9aE4Tc7l5OqIXLOlO9eP1NtfOKXSrev9zLbzirv1oxwmvuXk6ohcq6Vb2Cf1LtvOKDtVvZGX"
    "Qu184qb9aMcJud68nVPajJcq6Vb2DrsXa+cVNu1G9WM9jbYfjFVX1oxwm53rydTQuXdKN6n3PtvOKOlG9X7m23nFTfrRjhdfcvJ1FC5W7anewP"
    "s7GWp/Gco9Kt7Uydi7TznIr60Y4VW/3LydWgKJELlLtq97nLYq085ygdrd70x0JtPOcrvloyrKa+9eTrQiEELlVPane0ftbFWo/Gcsh2p3qx+p"
    "lt5xU360ZHldfcvJ1BC5b0q3rT+plt5zkxtTvUOuxttP8Yqq+tGOFVv9y8nUDCS5gdqN6fLY2284pdKd6s/qZbecUd9aMcJud68nUc0u9cw6U7"
    "1Yy2MtvOKj0p3rAfqZan8Yqb9aE4Tc715OopZyuXdKt68/qXa+cUjtVvY+5Vt5xV360NLKa+9eTqaULlnSrex9yrbzin0q3rx+pVt5zlHiFoxw"
    "mvvXk6ijmuXDavetz2KtfOKkNqd6vPYy184qq+tGOFXO5eTp6Fy87Vb1RpsVbH8YoG1O9U/2LtvOKjvpezI8qudy8nUJhRJ7lzI7Ub1fuZa+cU"
    "uk+9X7mWvnFKb60YWVV968nTSj9lcz6Tb0/uZbeaUjtPvUAy2Ltj+KVt31oy8Kr715OmIK5mNp96p/sZaj8UqD9p96w02LtfOK49+tGRZTX3ry"
    "dMJSkdS5gNqN7BOexNrH8YrINo96hEnYy1H4xW1fWjN8Jr715OlGFE+xc56Sb0/uZa+aVB2029TlsXa+cVHfWjM8Kq7l5OikE8lAsPUud9JN6x"
    "/sTa+c5SbtHvV57FWo/FKK+tGOFVd68nQS0xoVAszyC8A7aPep9zLXzSsZ2j3rz9XYq085y08QtGbWVVd68nSGUspfkFJz4ZwtyauanaPe0czs"
    "XaH8Zygdod7ROWxNnH8Zy43fT9mb4ZUv3rydEe6BBzBWu4knILwfz7vYJk7FWfmuT+e96w/sVZea5bV9aMw8rqf715Pclqgacrw5xvesTnsVZ+"
    "a5TZjW9H9vYy0H4pV+IWjMPKqu9eT2ZYAc1ieM8jC8k7Ft5hGWxtsT/FK13YrvSDstirQj+K5T4haE4VV3ryewgmpqtKswiq4gNzK843Ft58/W"
    "2KtfMcsdS+3m1DI2MtfNctLELRlWU1P968nqTQcaUy3RY2UnOaY4V5ll5vPznY6291QrKy93ktEHY238wo8StGOEVd68npKdEuBAbmtltFzGCa"
    "UyvJtxPebTqkjYq3j+If8AVZxjW8uBOxVvP8QqfErQnCq+5eS/qUHCoX8JH+Sk+k99HiLuIDmdV5upjG85zTGxFtn/AMwrTfie9EsgbF28fxT/"
    "AKq/ELRlWUVVfvXk9u6pccLQxxHLPJabyRVcHBhPOQvLtxfefk07E2/vqlYnX29F1Uu6FWsfxXf6qPELRl4PV/iLyezbXrPpBnGeEchotapSL7"
    "iS0GM15qnf7zR/Yq281yym83muM9DLUfiuVWIWhnhVXevJf1hxuyaQIiFOhbuDw4BeYfdbzRpsZa+a5ZKeJbzWtAOxlt5hR4laMcJq715PSXIq"
    "AMJBWm5rnPnMlVZxDeTVDWu2NtoH/MKQuN4jXkjY+2z/AOYVFiVoycJq715L+lcOp8FIjnKsqzaTmj1jg0RP2ZXh61XeU6qKjdkbXL/mOTrYjv"
    "Me0DodbEgf8VyvxFOhtZTU/wB68nrX0beo6G14/wDTC0KtMmu8AcQB1Xmflm9BzwRsXaxz/SuWw273mcWexVtn/wA0/wCqz8StCPKql0rp8l7Q"
    "ouNcZcit6lTe2jLOEPnI9S81Rut5DanE7Y63B7qh/wBVCtf7yZPDsfQ8w/6rXxKfsRZXW/30+T0Ytqlw57oLjq5Vd9QdTrEFsZZBVlPFN51MOH"
    "Q2hBEZVCsFa43mXLgeh1tllnUcnxK0LwirvXk2K9MkHqVzgdAvw14YM5zXnfUbyXMjofZ+a5FO33m0QSzZW1aDqBWcixK0ZOE1f4lPk9LctfTx"
    "FgDDEZKFpbvbUJc0Z9y8/wAO80ODuitsY66rlZPxbeI2ybSbsXbl7efrCq8QtGOE1d68l8cEuqtdlf1BOQ0W7Qp1LZ7W1KGQ1BOoXkxtNvSBaB"
    "sTQhuX+1KVXHd6FxWa87F22kZ1Ss/ELRl4VWv3Lyenvrq5iLWnwMn7MrUNKrc2orOZDs8lTtvt4z2/W2PtR+KVIX28RlIt6IWkfxXKrELRmXll"
    "fcvJd0aVW2ebkU2kgRnzWG8vrp2bGBoIg96pn4lvHdT4Oh9pGn+1ctepd7x6lMMGx9nlpNVyfELQ0sqr96l5MbrVz673iCSc1sUcNqvaS1sgLU"
    "bT3lcXF0PsM/8AmuW/bV941BruLZCxz6qrlfiVozPC33rybFDD6jajXcOh0Xo6l/VDBTFEMMD3ryb77eI0yzY+zn+K5DMQ3jGqHO2SswdP9q5Z"
    "+IWjORZXV3ryembWeCQBAK26GHVLqnx02/V5rzdG427e4Gpstaj2VCrzCrvaxvEy5wOnSZH7LzqnxCfszNWAqpU7a8mzVsKNtUDK5YHaiSoF1s"
    "0GarCJyjktTHOkVxcU6lvhDHkCM3FVPyTa6oQPmOiPa8pvaY6CjCtrnUiv26uGXdfDcFo12MY+bms6dGtMf5owF1WlQxG8t7d1O3ZSbTADY9Zn"
    "qPFaR2Z21rbb1sWvsFtXUfU+qo0g92Qyk+IXsrS0xtmzlzQfhVFlRxyYHFdJJut1Qe/t0WMPRaprVUx/fqc92to2NfZ25uKMipwNDmVRBbkdFm"
    "oXtC2saVux1P1nA0lzsmtEDxPctzaHZXaPEsCr29DC6VOs9oHFxlO32UxqlYspPwek+WAPPGTOSlul01Sd+5dw9WGVFVfuaFxRw65oVadVr6zn"
    "H6tQvzbPV1DuWDZKvQo4PUs7qoGvt7io0ZZwXGP5BWVPY3HqNAvt7ZjHtdIoucSx49usrcwnYfEX4/Vq1KDKFO5Y1zmgkgOaI/zK7FLcyeTiKK"
    "K7VVCrUFlVxPDvk7KVKo6Y+sYTtKPyxw9R9YH6uitBsIWwHVQY6lZYbs9Vw2u0UnB7JkzyXc3h85VaTU7SNahs5We0MqgRrAUzYnDnVmPLuHkA"
    "ea9FcV7qjUaKVNjslTX9K9unEmm0E96baONWv5Ki0qYcyq91ai31vIvKqq9sKl257WtgmQArCvgd2HcbmhYLPDL2jijH1G8VLmJVVaFVt6la62"
    "qhpD25arzNWzJrOHDkXH+q61d4Wy4sXOtrcA6BeVq7NXYJBYJmVtVHE6YPK08MY6nTc18l2RHZVnZYKW16bvVcMlvvzVu3ALynRLQxusrcZbYk"
    "2hTpODQ1mmSGYLujglZtJr2sMEckKNtVvfkpp1az+IaQhJEH5/bo922JbyNtqVhRpvbY0iHXNYNya3qnr1X6H7I7LYPsfs7QwfB7WlRo02wS1u"
    "ZPMleJ3EbK4Ls7ujwx+F2vq6l1RbWrVHZue4icz7yuphoC8fLMFRZtbXVs+/8AXHqO/mWKqstxRQ4S/le7GIAiAo8ILpICmAISXpxqfCKp9RRC"
    "I5KQTOqNJiWQkokQpHRJIQkWhkIkkJpxkkIzJEHrCZIGgS5pwkISRknUBHuCkAJQUhCSJ9yMo0CDqm3VIRZEASNB4I0MEBSRASFoSSJjkEZDkE"
    "IVhGpDU8vBOO4IaEzkVGkybTFHcEctAm3RLmiSXsExQI0TAHUE0ic1eRZDvhHfCSlyUhaGZFE9SUAHRCcBWEbTF4J5nqQQmjgkkfaAlHVCnyQp"
    "sozLIQSZgJx7Ezqkry0NpgnnyhIaqSNJmWxe4JT1wpBI6qQtCJikToEH3JHJNXkb2g5ckDvhCFGkYdTDnyRAHIIQkLQUtge6EtToEFNGabYeCZ"
    "9yXNShSEZlkSD1IyRJQNVqEalh7Qj3BSS0UhGZYtOSc9yNQkdUhFTYyD3J5jkFGVLkrC0DYR3BEQNAhCkIksPaB4JQOoJoSEaVTAAxyT01A8Ek"
    "+SQhIa6AIjuCBqpHVTkR1MjHsQR3BB1TGisIsiDR1BEdwUhqg6rMISyMdwQB1gKUZJK8hIoHUEQOoJpjRGkJZGOoBBHKB4KRQNFEkJIx3Jx3Dw"
    "UlElahCWA9gRHOB4Jt0T5LMISyMA8gjhHUEwgaqoiqZGB1BOGxoEHJMaI0iyw5aDwSPeApJHRSEQjkeQTjub4IQryLLDhEaN8E+ERoPBA1QdFI"
    "Qliyn7IRA6gEIVhCQg9yBE6BCYCkISEdwS4e4JkpKiQgdQ8EobOgTQkISEN6giB2QhM6BIQligdyIHUmNU1IQkjw9wQAD+yFJI6pCEhDRyHgiO"
    "4eCSY1VhCWEDshKOpo8EykpCJLHDeYCUN7KZ1S5qllhwjqTgdkeCaEhDaZEiToPBERyHgpIUhCWRAHZHgjh/uhMKQVgSyHCOoIjuHgpJE5oJFA"
    "6m+CIHU3wTPJACkISxQJ0b4IgT9kR7FJCQhLIkDk0eCI/ujwTGiaQhLIx/dHgjh6mt8EzqgapCEsI62hKP7sJnVKUhCQhqCB1BCFYEjgdQRA7I"
    "QdUDVIQkRA7IRA6gmdUlIQkIE5AIAz0CYCOtWEJCB2QiOoBJCchI46wEEDshJP9lIQkUDqb4JQOy1HNNOQlhlEcITEdQQNUzk5OQkiQDyCUZ6D"
    "wTOqY0TkJFHUB4JRnoFI5KUZSnISQjLQIjrAUjooqQiSOB1BKBOgQmFSyxECNB4JQOoKaFIQkhA6h4IIHUPBPmgaqqBLFHcmG9wTORROSnLQjb"
    "FA1geCQA6h4KaidVUkJD3BIiepNA1QsiA64QQOQCmAJQeakLQhDTkPBBHcE+aFeRZYo6wEQJy/omgao0iCA/8A9CM+5ThRUhFkWo+yPBLhbObR"
    "4JlA1WoTG0wgDKAjTQBNIqQiCJHNo8Ep7h4KaRGSJIsigdSSaYWuQkU+xLQ6JwhQzIoMpFpBUgmdU6iSGXUjPkApISENpij2JcOcwFIpDRIQ2m"
    "RI7kEc/wDJTQryG0yETyHggjuCmhIQ2mQgzyTEgJnUIOikISJKO4KQCDorCG0yMZZa9yeYEDNCFIQEQYkpBqkhUqEBByCkHRyBQNU4CkIjbI8X"
    "WAoESVMgSkRkiSEshwdcKTWFvJM6hSOqpW2CRlCYzUhEkj9YjqSIkaEqZCbUhFkx8GUwE5jkpEc0khE2mKTyATBLtQPBAGaNCrCEsRaJzAQGtB"
    "+yFI6BI6KQi7THlCjEpjRInNEkJEWk9SYBaMwPBEmUOJhIRraH6wgfZb4KXrP7qx8kkhEkk5/W0FDXt4smgBRGqBlKQaTZk9a3m0qJfTjRYzok"
    "o0hAy6llLCl+giIMKJAShSEjSqeozRoEy0x7RmgUIrNe2oDAhCIChreVamQsqAa+0gqVM8NMjT281rhzmuBBUxVeTBMhUicoxVZc6TC1XBwMwr"
    "NzGup5gLWcwRCJmlSmaj3VHMggKDKQbVa4j2lbYY2VLhb1LSZh0JERVe1hayIWB4NR0uAWzwiRkgNHHorJxtGq2gSHHn7FA27nhrHgZLccYMBE"
    "nIqyZgrn0CyoRn7kLbc4yShUQf/Z"
)
