"""Recuperación documental (RAG) sobre el manual técnico local de redes."""
import json
import unicodedata
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Optional

MANUAL_PATH = Path(__file__).resolve().parent.parent / 'data' / 'manual_redes.json'


def _normalizar(texto: str) -> str:
    sin_tildes = ''.join(
        c for c in unicodedata.normalize('NFKD', texto.lower())
        if not unicodedata.combining(c)
    )
    return ' '.join(sin_tildes.split())


@lru_cache(maxsize=1)
def cargar_manual() -> List[Dict[str, Any]]:
    datos = json.loads(MANUAL_PATH.read_text(encoding='utf-8'))
    return datos.get('secciones', [])


def buscar_secciones(consulta: str, categoria: Optional[str] = None, limite: int = 2) -> List[Dict[str, Any]]:
    """Devuelve las secciones más relevantes del manual técnico según categoría y términos."""
    secciones = cargar_manual()
    tokens = {t for t in _normalizar(consulta).replace(',', ' ').replace('.', ' ').split() if len(t) > 2}

    puntuadas = []
    for seccion in secciones:
        puntaje = 0
        if categoria and seccion.get('categoria') == categoria:
            puntaje += 10

        claves = {_normalizar(p) for p in seccion.get('palabras_clave', [])}
        cuerpo = _normalizar(
            ' '.join([
                seccion.get('titulo', ''),
                *seccion.get('sintomas', []),
                *seccion.get('causas', []),
                *seccion.get('pasos', []),
                *seccion.get('comandos', []),
                *seccion.get('interpretacion_salida', []),
                *seccion.get('comandos_correccion', []),
            ])
        )
        for token in tokens:
            if token in claves:
                puntaje += 4
            elif token in cuerpo:
                puntaje += 1

        if puntaje > 0:
            puntuadas.append((puntaje, seccion))

    puntuadas.sort(key=lambda item: item[0], reverse=True)
    seleccionadas = [sec for _, sec in puntuadas[:limite]]

    if not seleccionadas:
        general = [s for s in secciones if s.get('categoria') == 'GENERAL']
        seleccionadas = general[:1] or secciones[:1]

    return seleccionadas
