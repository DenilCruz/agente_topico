"""Pruebas reproducibles de los 5 escenarios exigidos para el Agente de IA."""
import json
from unittest.mock import patch

from django.test import SimpleTestCase
from modules.agente.services.agente_service import ejecutar_agente
from modules.nlp.adapters.modelo_entrenado import ModeloNoDisponible


class _ClienteLLMSimulado:
    """Simula respuestas del Router (`completar`) y Tool Use (`completar_con_herramientas`)."""

    def __init__(self, respuestas_texto=None, turnos_tool_use=None):
        self._respuestas = iter(respuestas_texto or [])
        self._turnos = iter(turnos_tool_use or [])
        self.model = 'modelo-prueba'

    def completar(self, system_prompt, user_message):
        return next(self._respuestas)

    def completar_con_herramientas(self, messages, tools=None, system_prompt=None):
        return next(self._turnos)


def _tool_call(call_id, name, arguments):
    return {
        'id': call_id,
        'type': 'function',
        'function': {'name': name, 'arguments': json.dumps(arguments, ensure_ascii=False)},
    }


class PruebasAgenteIA(SimpleTestCase):
    @patch('modules.autenticacion.domain.models.AuditLog.objects.create')
    def test_caso_1_incidente_usa_modelo_nlp_real(self, _audit):
        """Caso 1: Solicitud válida que utiliza el modelo real del primer parcial vía Tool Use."""
        texto = 'Adyacencia OSPF atascada en EXSTART entre router R1 y su vecino por diferencia de MTU.'
        llm = _ClienteLLMSimulado(
            respuestas_texto=[
                json.dumps({
                    'ruta': 'INCIDENTE_TECNICO',
                    'confianza': 0.95,
                    'consulta_busqueda': 'vecindad OSPF EXSTART MTU',
                    'pregunta_aclaracion': '',
                }),
            ],
            turnos_tool_use=[
                {'content': '', 'tool_calls': [_tool_call('tc-1', 'clasificar_incidente_nlp', {'texto': texto})]},
                {'content': '', 'tool_calls': [_tool_call('tc-2', 'buscar_manual_tecnico', {'consulta': 'OSPF EXSTART MTU', 'categoria': 'FALLO_OSPF'})]},
                {'content': 'Diagnóstico **FALLO_OSPF**: revisa `show ip ospf neighbor` (Sección 7 · Fallos de vecindad y enrutamiento OSPF).', 'tool_calls': []},
            ],
        )
        resultado = ejecutar_agente(texto, llm_client=llm)
        self.assertEqual(resultado['ruta'], 'INCIDENTE_TECNICO')
        self.assertIsNotNone(resultado['diagnostico_nlp'])
        self.assertEqual(resultado['diagnostico_nlp']['categoria_predecida'], 'FALLO_OSPF')
        herramientas = [h['herramienta'] for h in resultado['herramientas_ejecutadas']]
        self.assertEqual(herramientas, ['clasificar_incidente_nlp', 'buscar_manual_tecnico'])
        self.assertEqual(resultado['secciones_citadas'][0]['id'], 'SEC-07')
        self.assertEqual(resultado['errores'], [])

    @patch('modules.autenticacion.domain.models.AuditLog.objects.create')
    def test_caso_2_consulta_documental_activa_otra_ruta(self, _audit):
        """Caso 2: Solicitud válida que activa la ruta documental sin invocar el clasificador."""
        llm = _ClienteLLMSimulado(
            respuestas_texto=[
                json.dumps({
                    'ruta': 'CONSULTA_DOCUMENTAL',
                    'confianza': 0.92,
                    'consulta_busqueda': 'comandos verificar trunk vlan nativa',
                    'pregunta_aclaracion': '',
                }),
            ],
            turnos_tool_use=[
                {'content': '', 'tool_calls': [_tool_call('tc-1', 'buscar_manual_tecnico', {'consulta': 'trunk vlan nativa'})]},
                {'content': 'Usa `show interfaces trunk` según la Sección 9 · VLANs, enlaces Trunk 802.1Q y DTP/VTP.', 'tool_calls': []},
            ],
        )
        resultado = ejecutar_agente(
            '¿Qué comandos uso para verificar la VLAN nativa en un enlace trunk?',
            llm_client=llm,
        )
        self.assertEqual(resultado['ruta'], 'CONSULTA_DOCUMENTAL')
        self.assertIsNone(resultado['diagnostico_nlp'])
        herramientas = [h['herramienta'] for h in resultado['herramientas_ejecutadas']]
        self.assertEqual(herramientas, ['buscar_manual_tecnico'])
        self.assertEqual(resultado['secciones_citadas'][0]['id'], 'SEC-09')

    @patch('modules.autenticacion.domain.models.AuditLog.objects.create')
    def test_caso_3_solicitud_incompleta_pide_informacion(self, _audit):
        """Caso 3: Solicitud incompleta (o confianza bajo umbral) que exige pedir información adicional."""
        llm = _ClienteLLMSimulado(
            respuestas_texto=[
                json.dumps({
                    'ruta': 'INCIDENTE_TECNICO',
                    'confianza': 0.35,
                    'consulta_busqueda': '',
                    'pregunta_aclaracion': '¿Qué equipo o segmento falla y qué síntoma ves exactamente?',
                }),
            ],
        )
        resultado = ejecutar_agente('No funciona la red', llm_client=llm)
        self.assertEqual(resultado['ruta'], 'SOLICITUD_INCOMPLETA')
        self.assertEqual(resultado['herramientas_ejecutadas'], [])
        self.assertIn('síntoma', resultado['respuesta'].lower())

    @patch('modules.autenticacion.domain.models.AuditLog.objects.create')
    def test_caso_4_solicitud_fuera_de_alcance(self, _audit):
        """Caso 4: Solicitud fuera del alcance definido para el agente."""
        llm = _ClienteLLMSimulado(
            respuestas_texto=[
                json.dumps({
                    'ruta': 'FUERA_DE_ALCANCE',
                    'confianza': 0.99,
                    'consulta_busqueda': '',
                    'pregunta_aclaracion': '',
                }),
            ],
        )
        resultado = ejecutar_agente('¿Me das una receta de pasta al pesto?', llm_client=llm)
        self.assertEqual(resultado['ruta'], 'FUERA_DE_ALCANCE')
        self.assertEqual(resultado['herramientas_ejecutadas'], [])
        self.assertIn('fuera del alcance', resultado['respuesta'].lower())

    @patch('modules.autenticacion.domain.models.AuditLog.objects.create')
    @patch('modules.agente.services.herramientas.predecir_diagnostico', side_effect=ModeloNoDisponible())
    def test_caso_5_fallo_servicio_prediccion(self, _mock_pred, _audit):
        """Caso 5: Fallo del servicio de predicción con respuesta clara y error registrado."""
        texto = 'Ninguna computadora del laboratorio recibe IP por DHCP.'
        llm = _ClienteLLMSimulado(
            respuestas_texto=[
                json.dumps({
                    'ruta': 'INCIDENTE_TECNICO',
                    'confianza': 0.9,
                    'consulta_busqueda': 'fallo dhcp sin ip',
                    'pregunta_aclaracion': '',
                }),
            ],
            turnos_tool_use=[
                {'content': '', 'tool_calls': [_tool_call('tc-1', 'clasificar_incidente_nlp', {'texto': texto})]},
                {'content': 'El servicio de predicción no está disponible.', 'tool_calls': []},
            ],
        )
        resultado = ejecutar_agente(texto, llm_client=llm)
        self.assertEqual(resultado['ruta'], 'INCIDENTE_TECNICO')
        self.assertIsNone(resultado['diagnostico_nlp'])
        self.assertEqual(len(resultado['errores']), 1)
        self.assertEqual(resultado['errores'][0]['codigo'], 'MODELO_NO_DISPONIBLE')
        self.assertIn('no está disponible', resultado['respuesta'].lower())
