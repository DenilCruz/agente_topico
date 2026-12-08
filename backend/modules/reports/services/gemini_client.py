"""Cliente de Google Gemini usando el endpoint compatible con OpenAI Chat Completions."""
import json
import os
import time
import requests
from core.exceptions import DomainException

GEMINI_OPENAI_URL = 'https://generativelanguage.googleapis.com/v1beta/openai/chat/completions'
CODIGOS_REINTENTO = (502, 503, 504)


class GeminiClient:
    def __init__(self):
        self.api_key = os.environ.get('GEMINI_API_KEY', '')
        self.model = os.environ.get('GEMINI_MODEL', 'gemini-3.5-flash-lite')
        self.timeout = int(os.environ.get('GEMINI_TIMEOUT_SECONDS', '30'))

    def _enviar(self, payload):
        if not self.api_key:
            raise DomainException('GEMINI_API_KEY no está configurada en el backend.', code='LLM_NOT_CONFIGURED')
        respuesta = None
        for intento in range(3):
            try:
                respuesta = requests.post(
                    GEMINI_OPENAI_URL,
                    headers={'Authorization': f'Bearer {self.api_key}', 'Content-Type': 'application/json'},
                    json=payload,
                    timeout=self.timeout,
                )
            except requests.Timeout as error:
                raise DomainException('Gemini no respondió a tiempo.', code='LLM_TIMEOUT') from error
            except requests.RequestException as error:
                raise DomainException('No se pudo conectar con Gemini.', code='LLM_CONNECTION_ERROR') from error
            if respuesta.status_code not in CODIGOS_REINTENTO or intento == 2:
                break
            time.sleep(1.2 * (intento + 1))
        if respuesta.status_code != 200:
            mensajes = {
                401: 'La clave de Gemini no es válida.',
                403: 'La clave de Gemini no tiene permiso para el modelo configurado.',
                404: 'El modelo de Gemini configurado no está disponible.',
                429: 'Gemini alcanzó su límite de uso. Intenta más tarde.',
                503: 'Gemini está temporalmente sobrecargado (HTTP 503). Intenta de nuevo en unos segundos.',
            }
            raise DomainException(
                mensajes.get(respuesta.status_code, f'Gemini respondió con HTTP {respuesta.status_code}.'),
                code='LLM_REQUEST_FAILED',
            )
        try:
            return respuesta.json()['choices'][0]['message']
        except (ValueError, KeyError, IndexError, TypeError) as error:
            raise DomainException('Gemini devolvió una respuesta inválida.', code='LLM_BAD_RESPONSE') from error

    def completar(self, system_prompt, user_message, imagen=None):
        user_content = user_message
        if imagen:
            user_content = [
                {'type': 'text', 'text': user_message},
                {'type': 'image_url', 'image_url': {'url': imagen}},
            ]
        msg = self._enviar({
            'model': self.model,
            'temperature': 0.2,
            'messages': [
                {'role': 'system', 'content': system_prompt},
                {'role': 'user', 'content': user_content},
            ],
        })
        contenido = msg.get('content')
        if not isinstance(contenido, str) or not contenido.strip():
            raise DomainException('Gemini devolvió una respuesta vacía.', code='LLM_BAD_RESPONSE')
        return contenido.strip()

    def completar_con_herramientas(self, messages, tools=None, system_prompt=None):
        mensajes_api = []
        if system_prompt:
            mensajes_api.append({'role': 'system', 'content': system_prompt})
        mensajes_api.extend(messages)
        payload = {'model': self.model, 'temperature': 0.2, 'messages': mensajes_api}
        if tools:
            payload['tools'] = tools
            payload['tool_choice'] = 'auto'
        msg = self._enviar(payload)
        return {
            'content': (msg.get('content') or '').strip(),
            'tool_calls': msg.get('tool_calls') or [],
            'raw_message': msg,
        }

    def generar_resumen(self, metricas):
        from .report_service import SYSTEM_PROMPT
        return self.completar(
            SYSTEM_PROMPT.format(datos_json=json.dumps(metricas, ensure_ascii=False)),
            'Genera el resumen ejecutivo.',
        )
