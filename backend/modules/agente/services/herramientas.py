"""Contrato y ejecución acotada de herramientas para Tool Use (Patrón 1)."""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Tuple

from modules.nlp.adapters.modelo_entrenado import ModeloNoDisponible, predecir_diagnostico
from modules.agente.services.rag_manual import buscar_secciones

MAX_LLAMADAS_HERRAMIENTAS = 4


@dataclass
class Herramienta:
    """Define una función de Python y su contrato JSON Schema para el LLM."""

    nombre: str
    descripcion: str
    funcion: Callable[..., Any]
    parametros: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    requeridos: Optional[List[str]] = None

    def a_api(self) -> Dict[str, Any]:
        """Formato `tools` compatible con Groq / DeepSeek (OpenAI Chat Completions)."""
        requeridos = self.requeridos if self.requeridos is not None else list(self.parametros)
        return {
            'type': 'function',
            'function': {
                'name': self.nombre,
                'description': self.descripcion,
                'parameters': {
                    'type': 'object',
                    'properties': self.parametros,
                    'required': requeridos,
                    'additionalProperties': False,
                },
            },
        }


class RegistroHerramientas:
    """Catálogo y ejecutor acotado de herramientas con registro auditable."""

    def __init__(self, herramientas: List[Herramienta], max_llamadas: int = MAX_LLAMADAS_HERRAMIENTAS) -> None:
        self._por_nombre = {h.nombre: h for h in herramientas}
        self.max_llamadas = max_llamadas
        self.registro: List[Dict[str, Any]] = []
        self.errores: List[Dict[str, str]] = []
        self.ultimo_diagnostico: Optional[Dict[str, Any]] = None
        self.secciones_recuperadas: List[Dict[str, Any]] = []

    def a_api(self) -> List[Dict[str, Any]]:
        return [h.a_api() for h in self._por_nombre.values()]

    def ejecutar(self, nombre: str, entrada: Dict[str, Any]) -> Tuple[str, bool]:
        """Ejecuta una herramienta validada y devuelve (contenido_json, es_error)."""
        if len(self.registro) >= self.max_llamadas:
            msg = f"Se alcanzó el límite máximo de {self.max_llamadas} llamadas a herramientas."
            self.errores.append({'herramienta': nombre, 'codigo': 'TOOL_LIMIT_EXCEEDED', 'detalle': msg})
            return json.dumps({'error': msg}, ensure_ascii=False), True

        herramienta = self._por_nombre.get(nombre)
        if herramienta is None:
            msg = f"La herramienta '{nombre}' no está autorizada. Disponibles: {', '.join(self._por_nombre)}."
            self.errores.append({'herramienta': nombre, 'codigo': 'UNKNOWN_TOOL', 'detalle': msg})
            return json.dumps({'error': msg}, ensure_ascii=False), True

        try:
            resultado = herramienta.funcion(**entrada)
            self.registro.append({
                'herramienta': nombre,
                'argumentos': entrada,
                'estado': 'OK',
                'resultado': resultado if nombre != 'buscar_manual_tecnico' else {
                    'secciones_encontradas': [{'id': s['id'], 'titulo': s['titulo']} for s in resultado]
                },
            })
            if nombre == 'clasificar_incidente_nlp' and isinstance(resultado, dict):
                self.ultimo_diagnostico = resultado
            elif nombre == 'buscar_manual_tecnico' and isinstance(resultado, list):
                vistos = {s['id'] for s in self.secciones_recuperadas}
                for sec in resultado:
                    if sec['id'] not in vistos:
                        self.secciones_recuperadas.append(sec)
                        vistos.add(sec['id'])
            return json.dumps(resultado, ensure_ascii=False, default=str), False
        except ModeloNoDisponible as exc:
            error_info = {'herramienta': nombre, 'codigo': 'MODELO_NO_DISPONIBLE', 'detalle': str(exc.detail)}
            self.errores.append(error_info)
            self.registro.append({'herramienta': nombre, 'argumentos': entrada, 'estado': 'ERROR', 'error': str(exc.detail)})
            return json.dumps({'error': str(exc.detail), 'codigo': 'MODELO_NO_DISPONIBLE'}, ensure_ascii=False), True
        except Exception as exc:
            error_info = {'herramienta': nombre, 'codigo': type(exc).__name__, 'detalle': str(exc)}
            self.errores.append(error_info)
            self.registro.append({'herramienta': nombre, 'argumentos': entrada, 'estado': 'ERROR', 'error': str(exc)})
            return json.dumps({'error': str(exc)}, ensure_ascii=False), True


def _tool_clasificar_incidente_nlp(texto: str) -> Dict[str, Any]:
    texto_limpio = (texto or '').strip()
    if len(texto_limpio) < 10:
        raise ValueError('El texto para clasificar debe tener al menos 10 caracteres.')
    return predecir_diagnostico(texto_limpio)


def _tool_buscar_manual_tecnico(consulta: str, categoria: Optional[str] = None) -> List[Dict[str, Any]]:
    return buscar_secciones(consulta=consulta, categoria=categoria, limite=2)


def crear_registro_herramientas(incluir_clasificador: bool = True) -> RegistroHerramientas:
    """Construye el catálogo de herramientas según el especialista elegido por el Router."""
    herramientas: List[Herramienta] = []
    if incluir_clasificador:
        herramientas.append(
            Herramienta(
                nombre='clasificar_incidente_nlp',
                descripcion=(
                    'Clasifica la descripción de una falla de red usando el modelo NLP real del primer parcial. '
                    'Úsala siempre primero ante cualquier incidente técnico para obtener la categoría real y probabilidad.'
                ),
                funcion=_tool_clasificar_incidente_nlp,
                parametros={
                    'texto': {
                        'type': 'string',
                        'description': 'Descripción completa de la falla reportada por el usuario (mínimo 10 caracteres).',
                    }
                },
                requeridos=['texto'],
            )
        )
    herramientas.append(
        Herramienta(
            nombre='buscar_manual_tecnico',
            descripcion=(
                'Recupera las secciones relevantes del manual técnico de redes (RAG) con comandos de verificación, '
                'interpretación de salida y comandos de corrección. Úsala con la categoría predicha o palabras clave técnicas.'
            ),
            funcion=_tool_buscar_manual_tecnico,
            parametros={
                'consulta': {
                    'type': 'string',
                    'description': 'Términos técnicos de búsqueda en español (ej. "OSPF EXSTART MTU", "VLAN trunk nativa").',
                },
                'categoria': {
                    'type': 'string',
                    'description': 'Categoría opcional devuelta por clasificar_incidente_nlp (ej. FALLO_OSPF, FALLO_DHCP).',
                },
            },
            requeridos=['consulta'],
        )
    )
    return RegistroHerramientas(herramientas)
