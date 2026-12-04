# Validación de KPIs (LTE, UMTS y 5G)

Dashboard en Streamlit que valida el export **NPO Monitoring (Nokia FL16A)** contra los umbrales de
**KPIs_LTE.xlsx**. Solo se carga el archivo de datos; la comparación es automática.

## Uso

```bash
pip install -r requirements.txt
streamlit run app.py
```

1. Cargue el export (`.xlsx` o `.csv`) en la barra lateral. Se lee la hoja `Data` (o `Seguimientos`).
2. Elija la tecnología (LTE · 4G, UMTS · 3G o 5G · NR); se preselecciona según la columna de celda del export.
   Los umbrales se cargan solos desde `referencia/KPIs_LTE.xlsx`, `KPIs_UMTS.xlsx` o `KPIs_5G.xlsx`
   (también sirven en la raíz del repositorio). Si no están, se usa la copia de `umbrales_defecto.py`.
3. Elija el período (por defecto, los últimos 7 días del archivo), el juego de umbrales, el sitio y la banda.

## Cómo se evalúa

- **Umbral por banda**: la banda es la letra del sufijo de la celda (`BOG.Lucero-2_M3` → `M`)
  y se usa la columna `Sectores_M` de KPIs_LTE.
- **Valor por celda**: promedio de las horas del período (los KPIs `Max ...` usan el máximo),
  o bien la peor hora.
- **Operador** (`>=`, `<=`, …) tomado de KPIs_LTE. El resultado es `PASA` / `NO PASA`. También se muestra
  el % de horas dentro de umbral.
- **RTWP**: por defecto solo de 2 a 4 h (criterio de la hoja Graficos). El valor 0 (antena no instalada) se ignora.
- **Bloques**: KPIs_LTE repite la lista de 22 KPIs con otros umbrales (filas 24–45). Cada repetición
  se ofrece como "Bloque 2" para elegir.
- Las columnas se emparejan por nombre exacto (sin importar espacios ni mayúsculas) entre la columna `Kpis`
  de KPIs_LTE y los encabezados del export. La pestaña *KPIs_LTE* muestra qué columna se usó para cada KPI.

## Vistas

Veredicto del período · matriz celda × KPI · fallas con reporte Excel descargable · tendencia horaria con
línea de umbral · evolución diaria por celda · referencia aplicada.

## Estructura

| Archivo | Contenido |
|---|---|
| `app.py` | Interfaz Streamlit |
| `kpi_validator.py` | Lectura de archivos y lógica de validación (sin Streamlit) |
| `referencia/KPIs_LTE.xlsx` | Umbrales de referencia |
| `tests/` | Pruebas (`python -m pytest tests`) |

Los exports con datos de red no se versionan (ver `.gitignore`).
