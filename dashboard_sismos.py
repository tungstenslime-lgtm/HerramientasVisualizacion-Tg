# -*- coding: utf-8 -*-
"""
Tablero de sismos en México y la región fronteriza — datos en vivo del USGS
Herramientas de Visualización · IDIA223-4 · Evaluación de tablero (Jairo Pacindo Piña)

Fuente de datos: U.S. Geological Survey (USGS), Earthquake Hazards Program,
API FDSN Event Web Service. No requiere clave ni token.

    GET https://earthquake.usgs.gov/fdsnws/event/1/query?format=geojson
        &starttime=<inicio>&minlatitude=14&maxlatitude=33
        &minlongitude=-118&maxlongitude=-86&minmagnitude=<mínima>&orderby=time

Ejecutar con:
    streamlit run dashboard_sismos.py
"""

import altair as alt
import json
import pandas as pd
import requests
import streamlit as st
from datetime import datetime, timedelta, timezone
from pathlib import Path

# ---------------------------------------------------------------- paleta del curso
GRIS = "#B9C3D1"      # contexto
AZUL = "#1C4C9A"      # lo que se destaca
NARANJA = "#E69F00"   # varios colores / referencia (media)
CELESTE = "#56B4E9"   # varios colores
VERDE = "#009E73"     # varios colores / mediana
AZUL_CLARO = "#0072B2"  # varios colores
ROJO_SUAVE = "#D55E00"  # solo para sismos fuertes (misma familia daltónica Okabe-Ito)

# ---------------------------------------------------------------- paleta estilo Colvin (solo diseño)
CREMA = "#FAF6EF"          # fondo general
CREMA_SIDEBAR = "#F5EEE2"  # fondo de la barra lateral
TARJETA = "#FFFDF9"        # fondo de las tarjetas
BORDE_CALIDO = "#E8DFD3"   # bordes tenues de las tarjetas
TEXTO = "#2B2620"          # texto oscuro cálido
TEXTO_SUAVE = "#6B5D4F"    # texto secundario
BURDEOS = "#7A2E3A"        # acento (detalles y énfasis)
DURAZNO = "#F3E3D3"        # fondos suaves
GRIS_CALIDO_MAPA = "#E9E2D6"  # base del mapa (gris cálido claro)
REJILLA = "#EDE4D6"        # líneas de rejilla de las gráficas

USGS_URL = "https://earthquake.usgs.gov/fdsnws/event/1/query"
BBOX = dict(minlatitude=14, maxlatitude=33, minlongitude=-118, maxlongitude=-86)

st.set_page_config(
    page_title="Sismos en México — Tablero en vivo (USGS)",
    layout="wide",
)

# ---------------------------------------------------------------- estilo Colvin (Fraunces + Montserrat, fondo crema)
st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Fraunces:ital,opsz,wght@0,9..144,400;0,9..144,500;0,9..144,600;1,9..144,400;1,9..144,500&family=Montserrat:wght@400;600;700;800&display=swap');
    html, body, [class*="css"] {
        font-family: 'Montserrat', sans-serif;
        font-variant-numeric: tabular-nums;
        color: #2B2620;
    }
    /* El fondo crema es fijo, así que el color de texto también debe serlo.
       Sin estas reglas, en modo oscuro Streamlit pone el texto casi blanco
       y sobre el crema no se lee (bug reportado 2026-12-06: el párrafo
       "México tiembla todos los días..." se veía casi invisible).
       La regla anterior con [class*="css"] no alcanzaba: en Streamlit 1.68
       las clases generadas son st-emotion-cache-*, no css-*. Por eso se
       fija el color directamente sobre los contenedores y elementos de
       texto de Streamlit, con !important para que gane al tema. */
    .stApp, [data-testid="stAppViewContainer"], [data-testid="stSidebar"] {
        color: #2B2620;
    }
    .stApp p, .stApp li, .stApp label,
    [data-testid="stMarkdownContainer"] p,
    [data-testid="stWidgetLabel"] p,
    [data-testid="stAlert"] p,
    [data-testid="stSidebar"] p, [data-testid="stSidebar"] label,
    [data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p {
        color: #2B2620 !important;
    }
    /* Captions y texto secundario: tenue pero legible sobre crema/blanco. */
    [data-testid="stCaptionContainer"],
    [data-testid="stCaptionContainer"] p {
        color: #6B5D4F !important;
    }
    [data-testid="stAppViewContainer"] { background-color: #FAF6EF; }
    [data-testid="stSidebar"] { background-color: #F5EEE2; }
    h1, h2, h3 { font-family: 'Fraunces', serif; color: #2B2620; }
    a { color: #7A2E3A; }
    hr { border-color: #E8DFD3; }
    .colvin-kicker {
        font-family: 'Montserrat', sans-serif;
        font-weight: 700; font-size: 12px; letter-spacing: .16em;
        text-transform: uppercase; color: #7A2E3A; margin-bottom: 6px;
    }
    .colvin-h1 {
        font-family: 'Fraunces', serif; font-weight: 600;
        font-size: 52px; line-height: 1.05; color: #2B2620; margin: 0 0 10px 0;
    }
    .colvin-h1 em, .colvin-h2 em { font-style: italic; font-weight: 500; }
    .colvin-h2 {
        font-family: 'Fraunces', serif; font-weight: 500;
        font-size: 30px; line-height: 1.15; color: #2B2620; margin: 0 0 12px 0;
    }
    .colvin-sub {
        font-family: 'Fraunces', serif; font-style: italic;
        font-size: 21px; color: #6B5D4F; margin: 0 0 18px 0;
    }
    .colvin-meta {
        font-family: 'Montserrat', sans-serif; font-weight: 600;
        font-size: 12px; letter-spacing: .12em; text-transform: uppercase;
        color: #6B5D4F; margin-bottom: 22px;
    }
    .colvin-card {
        background: #FFFDF9; border: 1px solid #E8DFD3; border-radius: 14px;
        padding: 22px 24px; box-shadow: 0 1px 3px rgba(122, 46, 58, .06);
        margin-bottom: 16px;
    }
    .colvin-metric-label {
        font-family: 'Montserrat', sans-serif; font-weight: 700;
        font-size: 11px; letter-spacing: .14em; text-transform: uppercase;
        color: #6B5D4F; margin-bottom: 8px;
    }
    .colvin-metric-value {
        font-family: 'Montserrat', sans-serif; font-weight: 800;
        font-size: 34px; line-height: 1; color: #2B2620;
        font-variant-numeric: tabular-nums;
    }
    .colvin-metric-value em { font-style: normal; color: #7A2E3A; }
    .badge-activa, .badge-inactiva {
        font-family: 'Montserrat', sans-serif; font-weight: 700; font-size: 12px;
        letter-spacing: .08em; padding: 4px 12px; border-radius: 999px;
        white-space: nowrap;
    }
    .badge-activa { background: #E7F2E6; color: #1E6B34; border: 1px solid #BFDCC0; }
    .badge-inactiva { background: #FBEDE8; color: #A33B2E; border: 1px solid #F0C9BE; }
    .colvin-decision-titulo {
        font-family: 'Fraunces', serif; font-weight: 600; font-size: 21px;
        color: #2B2620;
    }
    .colvin-decision p { margin-bottom: 6px; }
    </style>
    """,
    unsafe_allow_html=True,
)


def estilo_colvin(chart):
    """Aplica la estética Colvin a una gráfica Altair: fondo transparente para
    que se vea el crema, ejes y rejilla en tonos cálidos."""
    return (
        chart.configure(background="transparent")
        .configure_axis(
            labelColor=TEXTO_SUAVE, titleColor=TEXTO, gridColor=REJILLA,
            tickColor="#C9BBA6", labelFont="Montserrat", titleFont="Montserrat",
        )
        .configure_legend(
            labelColor=TEXTO, titleColor=TEXTO,
            labelFont="Montserrat", titleFont="Montserrat",
        )
        .configure_view(strokeWidth=0)
    )


# ---------------------------------------------------------------- datos en vivo (con caché)
@st.cache_data(ttl=600)
def cargar_sismos(dias: int, mag_minima: float) -> pd.DataFrame:
    """Consulta la API del USGS y devuelve un DataFrame limpio.

    El caché de 10 minutos (ttl=600) evita consultar la API en cada
    interacción (cada movimiento del deslizador haría una llamada nueva)
    y protege contra el límite de peticiones del servicio, mientras los
    datos siguen siendo recientes: el USGS publica los sismos con pocos
    minutos de retraso, así que un dato de hace 10 minutos sigue siendo
    "en vivo" para este tablero.
    """
    inicio = (datetime.now(timezone.utc) - timedelta(days=dias)).strftime("%Y-%m-%dT%H:%M:%S")
    params = {
        "format": "geojson",
        "starttime": inicio,
        **BBOX,
        "minmagnitude": mag_minima,
        "orderby": "time",
    }
    resp = requests.get(USGS_URL, params=params, timeout=30)
    resp.raise_for_status()
    datos = resp.json()

    filas = []
    for f in datos.get("features", []):
        prop = f.get("properties", {}) or {}
        geom = f.get("geometry", {}) or {}
        coords = geom.get("coordinates") or [None, None, None]
        filas.append(
            {
                "tiempo": prop.get("time"),
                "magnitud": prop.get("mag"),
                "lugar": prop.get("place"),
                "longitud": coords[0],
                "latitud": coords[1],
                "profundidad_km": coords[2],
            }
        )
    df = pd.DataFrame(filas)

    # Limpieza: la API ya filtra por fecha, zona y magnitud en el servidor.
    # Acá solo se descartan los registros que no sirven para graficar.
    if df.empty:
        return df
    df = df.dropna(subset=["magnitud", "latitud", "longitud", "tiempo"])
    df["tiempo"] = pd.to_datetime(df["tiempo"], unit="ms", utc=True).dt.tz_convert(
        "America/Mexico_City"
    )
    df = df.sort_values("tiempo").reset_index(drop=True)
    return df


# ---------------------------------------------------------------- barra lateral
st.sidebar.markdown(
    '<div style="font-family: \'Fraunces\', serif; font-weight: 600; '
    'font-size: 24px; color: #2B2620;">Filtros</div>',
    unsafe_allow_html=True,
)
st.sidebar.write("Ajustá el periodo y la magnitud mínima. El tablero vuelve a consultar la API del USGS con los nuevos valores.")
dias = st.sidebar.selectbox("Periodo", options=[7, 14, 30], index=2,
                            format_func=lambda d: f"Últimos {d} días")
mag_minima = st.sidebar.slider("Magnitud mínima", min_value=2.5, max_value=6.0,
                               value=2.5, step=0.5)
st.sidebar.markdown("---")
st.sidebar.write(
    "**Fuente:** USGS Earthquake Hazards Program  \n"
    "[earthquake.usgs.gov](https://earthquake.usgs.gov/earthquakes/feed/)  \n"
    "API pública, sin clave ni token."
)

# ---------------------------------------------------------------- carga de datos (con manejo de errores)
try:
    df = cargar_sismos(dias, mag_minima)
except requests.exceptions.RequestException as exc:
    st.error(
        "No se pudo conectar con la API del USGS en este momento "
        "(puede ser tu internet o el servicio). Revisá la conexión e "
        "intentá de nuevo en unos minutos. Detalle técnico: " + str(exc)
    )
    st.stop()

if df.empty:
    st.warning(
        "La API del USGS no devolvió sismos para ese periodo y esa magnitud mínima. "
        "Probá con más días o con una magnitud mínima más baja."
    )
    st.stop()

ahora = datetime.now(timezone.utc).strftime("%d/%m/%Y %H:%M UTC")

# ---------------------------------------------------------------- título e historia
st.markdown(
    '<div class="colvin-kicker">Herramientas de Visualización · IDIA223-4</div>',
    unsafe_allow_html=True,
)
st.markdown(
    '<div class="colvin-h1">Sismos en <em>México</em></div>',
    unsafe_allow_html=True,
)
st.markdown(
    '<div class="colvin-sub">Datos en vivo del USGS, con todo el detalle.</div>',
    unsafe_allow_html=True,
)
st.markdown(
    f'<div class="colvin-meta">Últimos {dias} días · Magnitud mínima {mag_minima} · '
    f"Actualizado {ahora}</div>",
    unsafe_allow_html=True,
)
st.write(
    "México tiembla todos los días: está sobre la zona donde la placa de Cocos se mete "
    "bajo la placa de Norteamérica, y esa fricción libera energía en forma de sismos. "
    "La mayoría son tan pequeños que nadie los siente, pero algunos superan la magnitud 6 "
    "y ahí sí importan: pueden dañar casas, hospitales y escuelas. Este tablero muestra "
    "los sismos que el Servicio Geológico de Estados Unidos (USGS) registró en México y su "
    "franja fronteriza en los últimos días, para entender **dónde** tiembla, **qué tan "
    "fuerte** y **qué conviene hacer** con esa información."
)

# ---------------------------------------------------------------- métricas
n_total = len(df)
mag_max = df["magnitud"].max()
mag_media = df["magnitud"].mean()
mag_mediana = df["magnitud"].median()
prof_media = df["profundidad_km"].mean()
n_fuertes = int((df["magnitud"] >= 5.0).sum())


def tarjeta_metrica(etiqueta: str, valor: str) -> None:
    """Una métrica estilo Colvin: etiqueta pequeña en mayúsculas y valor grande."""
    st.markdown(
        '<div class="colvin-card">'
        f'<div class="colvin-metric-label">{etiqueta}</div>'
        f'<div class="colvin-metric-value">{valor}</div>'
        "</div>",
        unsafe_allow_html=True,
    )


c1, c2, c3 = st.columns(3)
with c1:
    tarjeta_metrica("Sismos registrados", f"{n_total}")
with c2:
    tarjeta_metrica("Magnitud máxima", f"{mag_max:.1f}")
with c3:
    tarjeta_metrica("Magnitud media", f"{mag_media:.2f}")
c4, c5, c6 = st.columns(3)
with c4:
    tarjeta_metrica("Magnitud mediana", f"{mag_mediana:.2f}")
with c5:
    tarjeta_metrica("Profundidad media", f"{prof_media:.1f} km")
with c6:
    tarjeta_metrica("Sismos de M ≥ 5.0", f"{n_fuertes}")

st.markdown("---")

# ---------------------------------------------------------------- gráfica 1: serie temporal
st.markdown(
    '<div class="colvin-kicker">Serie temporal</div>'
    '<div class="colvin-h2">Cómo cambió <em>la magnitud</em> con el tiempo</div>',
    unsafe_allow_html=True,
)
st.write(
    "Cada punto es un sismo y su altura es su magnitud: mientras más alto, más fuerte. "
    "La línea naranja punteada marca la magnitud media del periodo, así se ve de un "
    "vistazo qué sismos estuvieron por encima de lo habitual y cuáles fueron solo "
    "ruido de fondo."
)
serie = alt.Chart(df).mark_line(color=AZUL, point=alt.OverlayMarkDef(color=AZUL, size=30)).encode(
    x=alt.X("tiempo:T", title="Fecha y hora (hora de Ciudad de México)"),
    y=alt.Y("magnitud:Q", title="Magnitud (escala Richter)", scale=alt.Scale(zero=False)),
    tooltip=[
        alt.Tooltip("tiempo:T", title="Fecha y hora"),
        alt.Tooltip("magnitud:Q", title="Magnitud", format=".1f"),
        alt.Tooltip("lugar:N", title="Lugar"),
        alt.Tooltip("profundidad_km:Q", title="Profundidad (km)", format=".1f"),
    ],
)
linea_media = (
    alt.Chart(pd.DataFrame({"media": [mag_media]}))
    .mark_rule(color=NARANJA, strokeDash=[6, 4], strokeWidth=2)
    .encode(y="media:Q")
)
texto_media = (
    alt.Chart(pd.DataFrame({"media": [mag_media], "t": [f"Media: {mag_media:.2f}"]}))
    .mark_text(align="left", dx=5, dy=-8, color=NARANJA, fontWeight="bold")
    .encode(y="media:Q", text="t:N")
)
st.altair_chart(
    estilo_colvin((serie + linea_media + texto_media).properties(height=320)),
    width="stretch",
)

st.markdown("---")

# ---------------------------------------------------------------- gráfica 2: mapa
st.markdown(
    '<div class="colvin-kicker">Mapa</div>'
    '<div class="colvin-h2">Dónde tembló: <em>mapa de epicentros</em></div>',
    unsafe_allow_html=True,
)
st.write(
    "Cada círculo es un sismo: mientras más grande y más naranja, mayor magnitud. "
    "Los sismos de magnitud 5 o más se marcan en rojo. Se ve que la actividad se "
    "concentra en el sur y el occidente del país y en la franja fronteriza del norte, "
    "que es donde las placas se mueven más."
)


def color_por_magnitud(m):
    if m >= 5.0:
        return "M ≥ 5.0"
    if m >= 3.5:
        return "3.5 – 4.9"
    return "< 3.5"


# Mapa base: estados de México (GeoJSON local, no depende de internet).
# Fuente: Natural Earth, vía https://github.com/angelnmara/geojson (mexicoHigh).
_RUTA_GEOJSON = Path(__file__).with_name("mexico_estados.geojson")
with open(_RUTA_GEOJSON, encoding="utf-8") as _f:
    _MEXICO = json.load(_f)

base_mapa = (
    alt.Chart(alt.Data(values=_MEXICO["features"]))
    .mark_geoshape(fill=GRIS_CALIDO_MAPA, stroke="#FAF6EF", strokeWidth=0.8)
    .project(type="mercator", center=[-102, 23], scale=1250)
    .properties(width=900, height=560)
)

df_mapa = df.copy()
df_mapa["nivel"] = df_mapa["magnitud"].apply(color_por_magnitud)
df_mapa["fecha_txt"] = df_mapa["tiempo"].dt.strftime("%d/%m/%Y %H:%M")

puntos_mapa = (
    alt.Chart(df_mapa)
    .mark_circle(opacity=0.85, stroke="white", strokeWidth=0.5)
    .encode(
        longitude="longitud:Q",
        latitude="latitud:Q",
        size=alt.Size("magnitud:Q", scale=alt.Scale(range=[30, 420]), legend=None,
                      title="Magnitud"),
        color=alt.Color(
            "nivel:N",
            scale=alt.Scale(
                domain=["< 3.5", "3.5 – 4.9", "M ≥ 5.0"],
                range=[CELESTE, NARANJA, ROJO_SUAVE],
            ),
            legend=alt.Legend(title="Magnitud"),
        ),
        tooltip=[
            alt.Tooltip("magnitud:Q", title="Magnitud", format=".1f"),
            alt.Tooltip("lugar:N", title="Lugar"),
            alt.Tooltip("fecha_txt:N", title="Fecha y hora"),
            alt.Tooltip("profundidad_km:Q", title="Profundidad (km)", format=".1f"),
        ],
    )
    .project(type="mercator", center=[-102, 23], scale=1250)
)

st.altair_chart(estilo_colvin(base_mapa + puntos_mapa), width="stretch")
st.caption(
    "Tamaño y color del círculo según la magnitud: celeste < 3.5 · naranja 3.5–4.9 · "
    "rojo ≥ 5.0. Los puntos fuera del mapa son de los estados fronterizos de EE. UU. "
    "que entran en el cuadro de consulta del USGS (latitud 14–33, longitud −118 a −86)."
)

st.markdown("---")

# ---------------------------------------------------------------- gráfica 3: histograma
st.markdown(
    '<div class="colvin-kicker">Distribución</div>'
    '<div class="colvin-h2">Qué magnitud es <em>lo normal</em></div>',
    unsafe_allow_html=True,
)
st.write(
    "La gran mayoría de los sismos son pequeños: la barra más alta está entre magnitud "
    "2.5 y 3.0. La línea verde marca la mediana (la mitad de los sismos está por debajo "
    "de ella) y la naranja la media. La media queda a la derecha de la mediana porque "
    "unos pocos sismos grandes la jalan hacia arriba: por eso se miran las dos juntas, "
    "la mediana dice cuál es el sismo típico y la media avisa cuánto pesan los grandes."
)
ancho_bin = 0.5
min_bin = float(df["magnitud"].min() // ancho_bin * ancho_bin)
max_bin = float(df["magnitud"].max() // ancho_bin * ancho_bin + ancho_bin)
# Bordes como lista (no IntervalIndex): con IntervalIndex pandas ignora
# include_lowest y los sismos de magnitud exactamente igual a la mínima (2.5)
# se caen del histograma. Con lista, include_lowest hace el primer intervalo
# cerrado a la izquierda y la suma de barras iguala el total de sismos.
bins = [min_bin + ancho_bin * i for i in range(int(round((max_bin - min_bin) / ancho_bin)) + 1)]
hist = (
    df.groupby(pd.cut(df["magnitud"], bins=bins, include_lowest=True), observed=True)
    .size()
    .reset_index(name="cantidad")
)
hist["centro"] = hist["magnitud"].apply(lambda i: i.mid)
hist["rango"] = hist["magnitud"].apply(lambda i: f"{i.left:.1f}–{i.right:.1f}")

barras = alt.Chart(hist).mark_bar(color=AZUL).encode(
    x=alt.X("centro:Q", title="Magnitud", bin=alt.Bin(step=ancho_bin)),
    y=alt.Y("cantidad:Q", title="Cantidad de sismos"),
    tooltip=[alt.Tooltip("rango:N", title="Magnitud"), alt.Tooltip("cantidad:Q", title="Sismos")],
)
regla_media = (
    alt.Chart(pd.DataFrame({"v": [mag_media]}))
    .mark_rule(color=NARANJA, strokeDash=[6, 4], strokeWidth=2)
    .encode(x="v:Q")
)
regla_mediana = (
    alt.Chart(pd.DataFrame({"v": [mag_mediana]}))
    .mark_rule(color=VERDE, strokeDash=[2, 2], strokeWidth=2)
    .encode(x="v:Q")
)
etiqueta_media = (
    alt.Chart(pd.DataFrame([{"v": mag_media, "t": f"Media: {mag_media:.2f}"}]))
    .mark_text(align="left", dx=5, dy=-10, color=NARANJA, fontWeight="bold")
    .encode(x="v:Q", text="t:N")
)
etiqueta_mediana = (
    alt.Chart(pd.DataFrame([{"v": mag_mediana, "t": f"Mediana: {mag_mediana:.2f}"}]))
    .mark_text(align="left", dx=5, dy=16, color=VERDE, fontWeight="bold")
    .encode(x="v:Q", text="t:N")
)
st.altair_chart(
    estilo_colvin(
        (barras + regla_media + regla_mediana + etiqueta_media + etiqueta_mediana).properties(height=320)
    ),
    width="stretch",
)
st.write(
    f"En este periodo la mediana es {mag_mediana:.2f} y la media es {mag_media:.2f}. "
    "Como la media es mayor que la mediana, la distribución está sesgada a la derecha: "
    "hay muchos sismos chicos y unos pocos grandes. El sismo típico es de magnitud "
    f"alrededor de {mag_mediana:.1f}; los de magnitud 5 o más son la excepción, no la regla."
)

st.markdown("---")

# ---------------------------------------------------------------- decisiones
st.markdown(
    '<div class="colvin-kicker">Decisiones</div>'
    '<div class="colvin-h2">Decisiones <em>con los datos</em> en vivo</div>',
    unsafe_allow_html=True,
)
st.write(
    "Tres decisiones concretas que se pueden tomar (o no) con los datos de este tablero. "
    "Cada una tiene su umbral y su responsable, y el tablero calcula en vivo si el umbral "
    "se alcanzó con los datos del periodo elegido."
)

n_m5 = int((df["magnitud"] >= 5.0).sum())
n_m4_somero = int(((df["magnitud"] >= 4.0) & (df["profundidad_km"] < 20)).sum())

decisiones = [
    {
        "titulo": "1 · Revisar la infraestructura crítica",
        "decision": "Inspección urgente de hospitales, escuelas y presas en los estados afectados.",
        "umbral": "Algún sismo de magnitud ≥ 6.0 en el periodo.",
        "responsable": "Coordinación Nacional de Protección Civil (CNPC)",
        "valor": f"Magnitud máxima del periodo: {mag_max:.1f}",
        "activa": mag_max >= 6.0,
    },
    {
        "titulo": "2 · Reforzar el monitoreo sísmico",
        "decision": "El Servicio Sismológico Nacional emite un boletín especial y refuerza el monitoreo de la zona.",
        "umbral": "3 o más sismos de magnitud ≥ 5.0 en 30 días.",
        "responsable": "Servicio Sismológico Nacional (SSN)",
        "valor": f"Sismos de M ≥ 5.0 en el periodo: {n_m5}",
        "activa": n_m5 >= 3,
    },
    {
        "titulo": "3 · Simulacros y difusión de protocolos",
        "decision": "Simulacros y difusión de protocolos de evacuación en los municipios con más actividad.",
        "umbral": "5 o más sismos de magnitud ≥ 4.0 y profundidad menor a 20 km en 30 días (someros, los que más se sienten).",
        "responsable": "Protección Civil estatal y municipal",
        "valor": f"Sismos de M ≥ 4.0 y profundidad < 20 km: {n_m4_somero}",
        "activa": n_m4_somero >= 5,
    },
]

for d in decisiones:
    badge = (
        '<span class="badge-activa">SE ACTIVA</span>'
        if d["activa"]
        else '<span class="badge-inactiva">NO SE ACTIVA</span>'
    )
    st.markdown(
        '<div class="colvin-card colvin-decision">'
        f'<div style="display: flex; justify-content: space-between; align-items: center; '
        f'gap: 12px; margin-bottom: 10px;">'
        f'<span class="colvin-decision-titulo">{d["titulo"]}</span>{badge}</div>'
        f"<p><strong>Decisión:</strong> {d['decision']}</p>"
        f"<p><strong>Umbral:</strong> {d['umbral']}</p>"
        f"<p><strong>Responsable:</strong> {d['responsable']}</p>"
        f"<p><strong>Valor en vivo:</strong> {d['valor']}</p>"
        "</div>",
        unsafe_allow_html=True,
    )

st.markdown("---")

# ---------------------------------------------------------------- datos y método
st.markdown(
    '<div class="colvin-kicker">Datos y método</div>'
    '<div class="colvin-h2">Datos <em>y método</em></div>',
    unsafe_allow_html=True,
)
st.write(
    "**Fuente:** U.S. Geological Survey (USGS), Earthquake Hazards Program. "
    "Los datos son públicos y la API no pide clave ni token."
)
st.code(
    "GET https://earthquake.usgs.gov/fdsnws/event/1/query\n"
    "    ?format=geojson\n"
    "    &starttime=<últimos 7, 14 o 30 días>\n"
    "    &minlatitude=14 &maxlatitude=33\n"
    "    &minlongitude=-118 &maxlongitude=-86\n"
    "    &minmagnitude=<2.5 a 6.0, según el filtro>\n"
    "    &orderby=time",
    language="text",
)
st.write(
    "**Limpieza aplicada:** la API ya filtra en el servidor por fecha, zona (latitud 14–33, "
    "longitud −118 a −86, México y la franja fronteriza) y magnitud mínima. En el tablero se "
    "descartan los registros sin magnitud o sin coordenadas (no se pueden graficar) y se "
    "convierte la fecha de milisegundos (UTC) a hora de Ciudad de México. No se inventa ni "
    "se rellena ningún dato: lo que ves es lo que devolvió la API."
)
st.write(
    "**Por qué se usa caché (`st.cache_data` con TTL de 10 minutos):** sin caché, cada "
    "cambio en los filtros haría una llamada nueva a la API, lo que la satura y puede "
    "devolver errores por exceso de peticiones. Con un caché de 10 minutos el tablero "
    "responde al instante y la API solo se consulta cuando hace falta; como el USGS "
    "publica los sismos con pocos minutos de retraso, los datos siguen siendo en vivo."
)
st.caption(
    "Tablero individual · Herramientas de Visualización IDIA223-4 · "
    "Datos: USGS (dominio público) · Hecho con Streamlit"
)
