#!/usr/bin/env python3
"""
Genera una tarjeta SVG con tus lenguajes más usados en GitHub.

Es una versión propia de la tarjeta "top-langs" de github-readme-stats
(layout compact, tema tokyonight), para no depender de un servicio externo.

Cómo funciona, en cuatro pasos:
  1. Pide a la API de GitHub la lista de tus repos públicos.
  2. Para cada repo (que no sea fork ni esté excluido), pide cuántos bytes
     de código hay en cada lenguaje.
  3. Suma los bytes de todos los repos y se queda con los N lenguajes más grandes.
  4. Dibuja el SVG y lo guarda en dist/top-langs.svg.

Solo usa la librería estándar de Python (no hay nada que instalar) y solo se
conecta a api.github.com.
"""

import json
import os
import sys
import urllib.error
import urllib.request
from html import escape

# ----------------------------------------------------------------------------
# CONFIGURACIÓN: aquí es donde se cambian cosas
# ----------------------------------------------------------------------------

# Usuario de GitHub. En Actions, GITHUB_REPOSITORY_OWNER ya trae tu usuario.
USUARIO = os.environ.get("GITHUB_REPOSITORY_OWNER", "omar-alejandre")

# Token que GitHub le da al workflow automáticamente (no es tuyo ni hay que crearlo).
TOKEN = os.environ.get("GITHUB_TOKEN")

# Dónde se guarda el SVG.
SALIDA = "dist/top-langs.svg"

# Texto de la tarjeta.
TITULO = "Lenguajes más usados"

# Cuántos lenguajes mostrar (la tarjeta original mostraba 6).
CANTIDAD = 6

# Repos que NO se cuentan. Se excluye tu repo del perfil porque ahí vive este
# mismo script y sumaría Python que no es parte de tus proyectos.
EXCLUIR_REPOS = {"omar-alejandre"}

# Lenguajes que no quieres que aparezcan, por ejemplo {"HTML", "CSS"}.
EXCLUIR_LENGUAJES = set()

# True = no cuenta repos archivados.
IGNORAR_ARCHIVADOS = True

# Colores del tema tokyonight (los mismos de la tarjeta que ya tenías).
COLOR_FONDO = "#1a1b27"
COLOR_TITULO = "#70a5fd"
COLOR_TEXTO = "#38bdae"
COLOR_BORDE = "#ffffff"
RADIO_BORDE = 8

# Colores de cada lenguaje (los mismos que usa GitHub). Si un lenguaje no está
# en esta lista, se pinta de gris. Puedes agregar los que necesites.
COLORES = {
    "Arduino": "#bd79d1",
    "Assembly": "#6E4C13",
    "Batchfile": "#C1F12E",
    "C": "#555555",
    "C#": "#178600",
    "C++": "#f34b7d",
    "CMake": "#DA3434",
    "CSS": "#663399",
    "Dart": "#00B4AB",
    "Dockerfile": "#384d54",
    "Go": "#00ADD8",
    "HTML": "#e34c26",
    "Java": "#b07219",
    "JavaScript": "#f1e05a",
    "Jupyter Notebook": "#DA5B0B",
    "Kotlin": "#A97BFF",
    "Lua": "#000080",
    "Makefile": "#427819",
    "Objective-C": "#438eff",
    "PHP": "#4F5D95",
    "PowerShell": "#012456",
    "Python": "#3572A5",
    "Ruby": "#701516",
    "Rust": "#dea584",
    "SCSS": "#c6538c",
    "Shell": "#89e051",
    "Swift": "#F05138",
    "TypeScript": "#3178c6",
    "Verilog": "#b2b7f8",
    "VHDL": "#adb2cb",
    "Vue": "#41b883",
}
COLOR_POR_DEFECTO = "#858585"


# ----------------------------------------------------------------------------
# PARTE 1: hablar con la API de GitHub
# ----------------------------------------------------------------------------

def pedir_a_github(ruta):
    """Hace una petición GET a la API de GitHub y devuelve el JSON ya convertido."""
    cabeceras = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "top-langs-script",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    if TOKEN:
        # El token solo se envía a api.github.com, a ningún otro sitio.
        cabeceras["Authorization"] = f"Bearer {TOKEN}"

    peticion = urllib.request.Request("https://api.github.com" + ruta, headers=cabeceras)
    with urllib.request.urlopen(peticion, timeout=30) as respuesta:
        return json.load(respuesta)


def sumar_bytes_por_lenguaje():
    """
    Recorre tus repos y devuelve un diccionario {lenguaje: bytes_totales}.
    Ejemplo: {"C++": 120000, "Kotlin": 90000, ...}
    """
    totales = {}
    pagina = 1

    while True:
        # La API entrega los repos en páginas de hasta 100.
        repos = pedir_a_github(f"/users/{USUARIO}/repos?type=owner&per_page=100&page={pagina}")
        if not repos:
            break  # ya no hay más páginas

        for repo in repos:
            nombre = repo["name"]
            if repo["fork"]:
                continue  # los forks no son código tuyo
            if nombre in EXCLUIR_REPOS:
                continue
            if IGNORAR_ARCHIVADOS and repo["archived"]:
                continue

            # Bytes de cada lenguaje dentro de este repo.
            lenguajes = pedir_a_github(f"/repos/{USUARIO}/{nombre}/languages")
            for lenguaje, cantidad in lenguajes.items():
                totales[lenguaje] = totales.get(lenguaje, 0) + cantidad

        pagina += 1

    return totales


# ----------------------------------------------------------------------------
# PARTE 2: convertir bytes en porcentajes
# ----------------------------------------------------------------------------

def calcular_porcentajes(totales):
    """
    Devuelve una lista [(lenguaje, porcentaje), ...] ordenada de mayor a menor.
    Igual que la tarjeta original, el porcentaje se calcula sobre la suma de los
    lenguajes que se muestran (por eso los porcentajes suman 100).
    """
    # Quitamos los lenguajes excluidos.
    filtrados = {n: b for n, b in totales.items() if n not in EXCLUIR_LENGUAJES}

    # Ordenamos por bytes, de mayor a menor, y nos quedamos con los primeros.
    mas_usados = sorted(filtrados.items(), key=lambda par: par[1], reverse=True)[:CANTIDAD]

    suma = sum(b for _, b in mas_usados)
    if suma == 0:
        return []
    return [(nombre, b * 100 / suma) for nombre, b in mas_usados]


# ----------------------------------------------------------------------------
# PARTE 3: dibujar el SVG
# ----------------------------------------------------------------------------

def construir_svg(porcentajes):
    """Recibe [(lenguaje, porcentaje), ...] y devuelve el texto del SVG."""
    ancho = 300
    filas = (len(porcentajes) + 1) // 2           # 2 columnas -> filas hacia arriba
    alto = 90 + filas * 25                         # alto de la tarjeta
    ancho_barra = ancho - 50                       # 25 px de margen a cada lado

    # --- La barra de colores de arriba ---
    # Cada lenguaje es un rectángulo cuyo ancho es proporcional a su porcentaje.
    segmentos = []
    x = 0.0
    for nombre, pct in porcentajes:
        color = COLORES.get(nombre, COLOR_POR_DEFECTO)
        w = ancho_barra * pct / 100
        segmentos.append(f'<rect x="{x:.2f}" y="0" width="{w:.2f}" height="8" fill="{color}"/>')
        x += w

    # --- La leyenda: puntito de color + "Lenguaje 12.34%" ---
    leyenda = []
    for i, (nombre, pct) in enumerate(porcentajes):
        color = COLORES.get(nombre, COLOR_POR_DEFECTO)
        col = i % 2            # 0 = columna izquierda, 1 = derecha
        fila = i // 2
        pos_x = 150 * col
        pos_y = 25 * fila
        retraso = (i + 3) * 150  # cada elemento aparece un poquito después del anterior
        leyenda.append(
            f'<g transform="translate({pos_x}, {pos_y})" class="aparecer" '
            f'style="animation-delay: {retraso}ms">'
            f'<circle cx="5" cy="6" r="5" fill="{color}"/>'
            f'<text x="15" y="10" class="lenguaje">{escape(nombre)} {pct:.2f}%</text>'
            f'</g>'
        )

    # --- Armamos todo el SVG ---
    return f'''<svg width="{ancho}" height="{alto}" viewBox="0 0 {ancho} {alto}" fill="none"
     xmlns="http://www.w3.org/2000/svg" role="img" aria-labelledby="titulo-tarjeta">
  <title id="titulo-tarjeta">{escape(TITULO)}</title>
  <style>
    .titulo {{ font: 600 18px 'Segoe UI', Ubuntu, Sans-Serif; fill: {COLOR_TITULO};
               animation: aparecer 0.8s ease-in-out forwards; }}
    .lenguaje {{ font: 400 11px 'Segoe UI', Ubuntu, Sans-Serif; fill: {COLOR_TEXTO}; }}
    .aparecer {{ opacity: 0; animation: aparecer 0.3s ease-in-out forwards; }}
    @keyframes aparecer {{ from {{ opacity: 0; }} to {{ opacity: 1; }} }}
  </style>

  <!-- Fondo y borde -->
  <rect x="0.5" y="0.5" rx="{RADIO_BORDE}" width="{ancho - 1}" height="{alto - 1}"
        fill="{COLOR_FONDO}" stroke="{COLOR_BORDE}"/>

  <!-- Título -->
  <text x="25" y="35" class="titulo">{escape(TITULO)}</text>

  <!-- Barra de colores (con las puntas redondeadas) -->
  <g transform="translate(25, 55)">
    <clipPath id="recorte-barra"><rect x="0" y="0" width="{ancho_barra}" height="8" rx="5"/></clipPath>
    <g clip-path="url(#recorte-barra)">
      {"".join(segmentos)}
    </g>

    <!-- Leyenda -->
    <g transform="translate(0, 25)">
      {"".join(leyenda)}
    </g>
  </g>
</svg>
'''


# ----------------------------------------------------------------------------
# PARTE 4: juntar todo
# ----------------------------------------------------------------------------

def main():
    try:
        totales = sumar_bytes_por_lenguaje()
    except urllib.error.URLError as error:
        # Si algo falla, terminamos con error y NO tocamos el SVG anterior.
        print(f"No se pudo consultar la API de GitHub: {error}", file=sys.stderr)
        sys.exit(1)

    porcentajes = calcular_porcentajes(totales)
    if not porcentajes:
        print("No se encontró código en tus repos; no se genera la tarjeta.", file=sys.stderr)
        sys.exit(1)

    os.makedirs(os.path.dirname(SALIDA), exist_ok=True)
    with open(SALIDA, "w", encoding="utf-8") as archivo:
        archivo.write(construir_svg(porcentajes))

    for nombre, pct in porcentajes:
        print(f"{nombre}: {pct:.2f}%")
    print(f"Tarjeta guardada en {SALIDA}")


if __name__ == "__main__":
    main()
