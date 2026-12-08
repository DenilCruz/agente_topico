"""Orquestador del Agente de IA: Router y especialistas + Tool use + Prompt chaining."""
import json
import re
from typing import Any, Dict, List, Optional

from core.exceptions import DomainException
from modules.autenticacion.audit import auditable
from modules.reports.services.report_service import crear_cliente_ia
from modules.agente.services.herramientas import RegistroHerramientas, crear_registro_herramientas

RUTAS_VALIDAS = {
    'INCIDENTE_TECNICO',
    'CONSULTA_DOCUMENTAL',
    'SOLICITUD_INCOMPLETA',
    'FUERA_DE_ALCANCE',
}

UMBRAL_CONFIANZA_ROUTER = 0.6
MAX_VUELTAS_TOOL_USE = 4

PROMPT_ROUTER = (
    "Eres el enrutador de un agente de mesa de ayuda de redes (Mi Red). "
    "No respondas al usuario ni uses herramientas. Analiza la solicitud actual (considerando el historial previo si existe) y responde ÚNICAMENTE con un objeto JSON válido:\n"
    '- "ruta": una de ["INCIDENTE_TECNICO", "CONSULTA_DOCUMENTAL", "SOLICITUD_INCOMPLETA", "FUERA_DE_ALCANCE"]\n'
    '- "confianza": número decimal entre 0.0 y 1.0 indicando qué tan clara es la intención (usa < 0.6 si es vaga)\n'
    '- "consulta_busqueda": frase técnica corta en español para buscar en el manual de redes (vacía si es incompleta o fuera de alcance)\n'
    '- "pregunta_aclaracion": si la ruta es SOLICITUD_INCOMPLETA o la confianza es baja, pide en una pregunta directa: qué equipo es, qué síntoma ves y qué comandos o cambios ya probaste (o su salida); si no, cadena vacía.\n\n'
    "Criterios:\n"
    "- INCIDENTE_TECNICO: el usuario describe un problema, falla, lentitud, desconexión, error o pega la salida de un comando de diagnóstico de una falla previa.\n"
    "- CONSULTA_DOCUMENTAL: pregunta técnica general sobre comandos, protocolos (OSPF, EIGRP, VLAN, STP, HSRP, ACL, NAT, DHCP, DNS, Wi-Fi) o procedimientos sin reportar una falla activa.\n"
    "- SOLICITUD_INCOMPLETA: mensaje demasiado vago (ej. 'no funciona', 'ayuda', 'falla la red') sin historial previo ni síntoma/equipo suficiente.\n"
    "- FUERA_DE_ALCANCE: tema ajeno a redes, telecomunicaciones o soporte técnico de Mi Red."
)

PROMPT_ESPECIALISTA_INCIDENTE = (
    "Eres el especialista de diagnóstico de incidentes NOC de Mi Red.\n"
    "Reglas de herramientas:\n"
    "1) Si es el primer reporte de la falla o cambia el problema, llama a `clasificar_incidente_nlp` con la descripción y a `buscar_manual_tecnico` con la categoría/términos clave.\n"
    "2) Si el usuario ya está respondiendo con la salida de un comando o historial previo de un problema ya identificado, ve directo al grano sin repetir comandos que ya ejecutó.\n"
    "3) Si `clasificar_incidente_nlp` falla porque el modelo no está disponible, informa claramente que el servicio de predicción no está disponible.\n\n"
    "Para tu respuesta final: sé directo y guiado, en español, SIN párrafos introductorios, SIN repetir el diagnóstico NLP ni citar el título del manual (eso ya se muestra en el panel de traza), SIN tablas Markdown, SIN etiquetas HTML (<br>), SIN emojis y SIN comillas invertidas dentro de negritas:\n"
    "- **Paso 1 · Qué ejecutar ahora en el CLI de <equipo concreto> (modo # si es Cisco IOS; puedes pegar todo junto o por línea):** bloque de código (```) solo con los comandos faltantes.\n"
    "- **Paso 2 · Qué buscar en la salida de cada comando y cómo corregir:** una viñeta por cada comando del Paso 1 con el formato exacto:\n"
    "  `En <nombre exacto del comando>: busca <columna, campo o palabra clave>; si ves <estado o valor erróneo> -> aplica:` seguido de un bloque de código (```) con los comandos de corrección.\n"
    "- **Siguiente paso:** indica en 1 línea que pegue aquí la salida del CLI si ya ejecutó algo o necesita confirmar el comando."
)

PROMPT_ESPECIALISTA_DOCUMENTAL = (
    "Eres el especialista documental de redes de Mi Red.\n"
    "Usa la herramienta `buscar_manual_tecnico` para recuperar las secciones relevantes del manual técnico antes de responder.\n"
    "Para tu respuesta final: sé directo y guiado, en español, SIN citar el título del manual (ya se muestra en el panel de traza), SIN tablas Markdown, SIN etiquetas HTML (<br>), SIN emojis y SIN comillas invertidas dentro de negritas:\n"
    "- **Paso 1 · Qué ejecutar y dónde:** indica claramente el equipo (router, switch o PC), si se pegan todos juntos o uno por uno, y colócalos en un bloque de código (```).\n"
    "- **Paso 2 · Qué buscar en cada comando y cómo corregir:** una viñeta por cada comando del Paso 1 indicando `En <comando>: busca <campo o palabra exacta>; si ves <fallo> -> aplica:` seguido de un bloque de código (```) con el comando de corrección."
)


def _extraer_json(texto: str) -> Dict[str, Any]:
    limpio = texto.strip()
    bloque = re.search(r'```(?:json)?\s*(\{.*?\})\s*```', limpio, re.DOTALL)
    if bloque:
        limpio = bloque.group(1)
    try:
        data = json.loads(limpio)
        if not isinstance(data, dict):
            raise ValueError('Se esperaba un objeto JSON.')
        return data
    except ValueError as exc:
        raise DomainException('El enrutador del agente devolvió un formato inválido.', code='AGENT_ROUTER_INVALID') from exc


def _construir_mensajes_historial(historial: Optional[List[Dict[str, str]]]) -> List[Dict[str, str]]:
    mensajes: List[Dict[str, str]] = []
    for item in (historial or [])[-8:]:
        texto = (item.get('texto') or '').strip()
        if not texto:
            continue
        rol = 'assistant' if item.get('autor') == 'agente' else 'user'
        mensajes.append({'role': rol, 'content': texto})
    return mensajes


def _ejecutar_ciclo_tool_use(
    cliente: Any,
    system_prompt: str,
    mensaje_usuario: str,
    registro: RegistroHerramientas,
    imagen: Optional[str] = None,
    historial: Optional[List[Dict[str, str]]] = None,
) -> str:
    """Ciclo real de Tool Use (Patrón 1): el modelo solicita herramientas y recibe sus resultados."""
    contenido_inicial: Any = mensaje_usuario
    if imagen:
        contenido_inicial = [
            {'type': 'text', 'text': mensaje_usuario},
            {'type': 'image_url', 'image_url': {'url': imagen}},
        ]
    mensajes: List[Dict[str, Any]] = [
        *_construir_mensajes_historial(historial),
        {'role': 'user', 'content': contenido_inicial},
    ]
    tools_api = registro.a_api()

    for _ in range(MAX_VUELTAS_TOOL_USE):
        turno = cliente.completar_con_herramientas(mensajes, tools=tools_api, system_prompt=system_prompt)
        llamadas = turno.get('tool_calls') or []
        if not llamadas:
            return turno.get('content') or 'No se generó respuesta final.'

        mensajes.append(turno.get('raw_message') or {'role': 'assistant', 'content': turno.get('content') or '', 'tool_calls': llamadas})
        for llamada in llamadas:
            fn = llamada.get('function', {})
            nombre = fn.get('name', '')
            args_raw = fn.get('arguments', '{}')
            try:
                argumentos = args_raw if isinstance(args_raw, dict) else json.loads(args_raw or '{}')
                if not isinstance(argumentos, dict):
                    raise ValueError('Los argumentos deben ser un objeto JSON.')
            except ValueError as exc:
                contenido_err = json.dumps({'error': f'Argumentos inválidos: {exc}'}, ensure_ascii=False)
                mensajes.append({'role': 'tool', 'tool_call_id': llamada.get('id', ''), 'content': contenido_err})
                continue

            contenido, _es_error = registro.ejecutar(nombre, argumentos)
            mensajes.append({'role': 'tool', 'tool_call_id': llamada.get('id', ''), 'content': contenido})

    return 'Se alcanzó el máximo de vueltas del agente sin obtener una respuesta final.'


@auditable('agente_ia')
def ejecutar_agente(
    solicitud: str,
    proveedor: str = 'gemini',
    llm_client: Optional[Any] = None,
    imagen: Optional[str] = None,
    historial: Optional[List[Dict[str, str]]] = None,
    request: Optional[Any] = None,
) -> Dict[str, Any]:
    """Ejecuta el flujo completo del agente: Router -> Compuerta -> Especialista (Tool Use) -> Respuesta."""
    texto = (solicitud or '').strip()
    if len(texto) < 2 or len(texto) > 2000:
        raise DomainException('La solicitud debe tener entre 2 y 2000 caracteres.', code='INVALID_INPUT')

    cliente = llm_client or crear_cliente_ia(proveedor)

    # Eslabón 1 (Prompt chaining) + Patrón 7 (Router y especialistas)
    resumen_historial = '\n'.join(
        f"{'Usuario' if h.get('autor') == 'usuario' else 'Agente'}: {(h.get('texto') or '').strip()[:300]}"
        for h in (historial or [])[-6:] if (h.get('texto') or '').strip()
    )
    entrada_router = f"Historial reciente:\n{resumen_historial}\n\nMensaje actual:\n{texto}" if resumen_historial else texto
    decision_raw = cliente.completar(PROMPT_ROUTER, entrada_router, imagen=imagen) if imagen else cliente.completar(PROMPT_ROUTER, entrada_router)
    decision = _extraer_json(decision_raw)
    ruta = decision.get('ruta', '')
    if ruta not in RUTAS_VALIDAS:
        raise DomainException(f"Ruta no permitida seleccionada por el agente: {ruta}", code='INVALID_ROUTE')

    try:
        confianza = float(decision.get('confianza', 1.0))
    except (TypeError, ValueError):
        confianza = 1.0

    # Compuerta de código: si confianza < umbral, pedir aclaración en vez de adivinar
    if ruta in ('INCIDENTE_TECNICO', 'CONSULTA_DOCUMENTAL') and confianza < UMBRAL_CONFIANZA_ROUTER:
        ruta = 'SOLICITUD_INCOMPLETA'

    registro = crear_registro_herramientas(incluir_clasificador=(ruta == 'INCIDENTE_TECNICO'))

    if ruta == 'SOLICITUD_INCOMPLETA':
        respuesta = (
            decision.get('pregunta_aclaracion')
            or 'Para ayudarte directo sin dar vueltas, dime: 1) qué equipo falla, 2) qué síntoma ves, y 3) qué comandos ya ejecutaste o qué salida te mostró.'
        )
    elif ruta == 'FUERA_DE_ALCANCE':
        respuesta = (
            'Esta solicitud está fuera del alcance del asistente de **Mi Red**. '
            'Solo puedo ayudarte con diagnóstico de incidentes de red y consultas del manual técnico '
            '(Wi-Fi, DHCP, DNS, latencia, OSPF, EIGRP, VLANs, STP/RSTP, HSRP, ACL y NAT).'
        )
    elif ruta == 'INCIDENTE_TECNICO':
        if len(texto) < 10:
            ruta = 'SOLICITUD_INCOMPLETA'
            respuesta = (
                'La descripción es demasiado corta para ejecutar el clasificador de incidentes. '
                'Por favor indica qué equipo o protocolo falla y qué síntoma ves.'
            )
        else:
            consulta_sugerida = (decision.get('consulta_busqueda') or '').strip()
            mensaje_especialista = (
                f"Incidente reportado por el usuario: {texto}\n"
                f"Pista de búsqueda del enrutador: {consulta_sugerida}"
            )
            respuesta = _ejecutar_ciclo_tool_use(
                cliente, PROMPT_ESPECIALISTA_INCIDENTE, mensaje_especialista, registro,
                imagen=imagen, historial=historial,
            )
            # Compuerta de fallo: si el servicio de predicción falló, garantizar respuesta clara
            if any(e.get('codigo') == 'MODELO_NO_DISPONIBLE' for e in registro.errores):
                respuesta = (
                    'No fue posible completar el diagnóstico automático porque el servicio de predicción NLP '
                    'no está disponible en este momento. Intenta nuevamente más tarde o consulta con un administrador.'
                )
    else:  # CONSULTA_DOCUMENTAL
        consulta_sugerida = (decision.get('consulta_busqueda') or texto).strip()
        mensaje_especialista = (
            f"Consulta del usuario: {texto}\n"
            f"Pista de búsqueda del enrutador: {consulta_sugerida}"
        )
        respuesta = _ejecutar_ciclo_tool_use(
            cliente, PROMPT_ESPECIALISTA_DOCUMENTAL, mensaje_especialista, registro,
            imagen=imagen, historial=historial,
        )

    return {
        'respuesta': respuesta,
        'ruta': ruta,
        'confianza_router': round(confianza, 2),
        'proveedor': proveedor,
        'modelo': getattr(cliente, 'model', 'desconocido'),
        'diagnostico_nlp': registro.ultimo_diagnostico,
        'secciones_citadas': [{'id': s['id'], 'titulo': s['titulo']} for s in registro.secciones_recuperadas],
        'herramientas_ejecutadas': registro.registro,
        'errores': registro.errores,
    }
