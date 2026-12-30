"""Funciones que se repiten en varios notebooks."""

from pathlib import Path

import pandas as pd
import requests
import time


def resumen_columnas(df):
    """Devuelve una fila por columna: tipo, nulos, valores distintos y un ejemplo."""
    return pd.DataFrame(
        {
            "tipo": df.dtypes.astype(str),
            "nulos": df.isna().sum(),
            "nulos_pct": (df.isna().mean() * 100).round(1),
            "distintos": df.nunique(),
            "ejemplo": [
                df[col].dropna().iloc[0] if df[col].notna().any() else None
                for col in df.columns
            ],
        }
    )


def leer_consultas(ruta):
    """Lee un fichero .sql y devuelve una lista de pares (título, consulta).

    El título es el último comentario que hay antes de cada consulta.
    """
    consultas = []
    titulo, lineas = "", []
    for linea in Path(ruta).read_text(encoding="utf-8").splitlines():
        if linea.strip().startswith("--"):
            titulo = linea.strip().removeprefix("--").strip()
        elif linea.strip():
            lineas.append(linea)
            if linea.rstrip().endswith(";"):
                consultas.append((titulo, "\n".join(lineas)))
                lineas = []
    return consultas


def comprobar_calidad(ruta, conexion):
    """Ejecuta las comprobaciones de un fichero .sql: cada una debe devolver 0 filas."""
    resultados = []
    for titulo, consulta in leer_consultas(ruta):
        filas = len(pd.read_sql(consulta, conexion))
        resultados.append(
            {"comprobacion": titulo, "filas": filas, "correcta": filas == 0}
        )
    return pd.DataFrame(resultados)


def pedir_json(url, cuerpo = None, intentos = 3, espera = 2):
    """Pide un JSON a una URL y lo devuelve. Si no responde, reintenta hasta 'intentos' veces,
    esperando 'espera' segundos entre cada intento.
    Si no lo consigue, avisa y devuleve None."""


    for intento in range (1, intentos +1):
        try:
            if cuerpo is None:
                respuesta = requests.get(url, timeout = 30)
            else:
                respuesta = requests.post(url, json = cuerpo, timeout = 30)
            respuesta.raise_for_status()
            return respuesta.json()
        except (requests.RequestException, ValueError) as error:
            print(f"Intento {intento} de {intentos} fallido en {url}: {error}")
            time.sleep(espera * intento)
    return None


def descargar_fichero (url, destino, bytes_esperados =None, intentos = 3, espera=2):

    """ Descarga un fichero y devuelve True si ha llegado entero.
    Si ya esta descargado, no lo vuelve a pedir
    Si falla, avisa y devuelve False y pasa al siguiente intento"""

    destino = Path(destino)
    if destino.exists() and destino.stat().st_size == bytes_esperados:
        print (f"Fichero {destino.name} ya descargado y coincide el tamaño esperado.")
        return True


    temporal = destino.with_name(destino.name + ".parcial")
    for intento in range(1, intentos + 1):
        try:
            with requests.get(url, stream=True, timeout=60) as respuesta:
                respuesta.raise_for_status()
                with open(temporal, "wb") as fichero:
                    for chunk in respuesta.iter_content(chunk_size = 1024 * 1024):
                        fichero.write(chunk)

            tamano = temporal.stat().st_size
            if bytes_esperados is not None and tamano != bytes_esperados:
                raise OSError(f" Llegaron {tamano} bytes de {bytes_esperados} esperados.")
            temporal.replace(destino)
            print(f"Fichero {destino.name} con tamaño: {tamano} MB.")

        except (requests.RequestException, OSError) as error:
            print(f"{destino.name}: Intento {intento} de {intentos} fallido: {error}")
            time.sleep(espera * intento)
    return False


def buscar_en_api(url, texto, max_paginas=100, pausa=1):
    """Busca un texto en la API de licit.es y devuelve la lista de páginas.

    La API da 100 resultados por página como máximo y un cursor para pedir la
    siguiente. Cuando el cursor llega vacío, no quedan más.
    """
    paginas = []
    cursor = None
    while len(paginas) < max_paginas:
        cuerpo = {"q": texto, "limit": 100}
        if cursor:
            cuerpo["cursor"] = cursor
        pagina = pedir_json(url, cuerpo)
        if pagina is None:
            print(f"Búsqueda incompleta: falla la página {len(paginas) + 1}")
            break
        paginas.append(pagina)
        cursor = pagina["cursor_siguiente"]
        if not cursor:
            break
        time.sleep(pausa)
    else:
        print(f"Búsqueda cortada en {max_paginas} páginas: puede haber más")
    return paginas
