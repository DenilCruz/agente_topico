from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from core.exceptions import DomainException
from modules.agente.api.serializers import AgenteSolicitudSerializer
from modules.agente.services.agente_service import ejecutar_agente
from modules.agente.services.rag_manual import cargar_manual


class AgenteEjecutarView(APIView):
    """POST /api/v1/agente/ejecutar/ — Ejecuta el agente de soporte de redes."""
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = AgenteSolicitudSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            resultado = ejecutar_agente(
                solicitud=serializer.validated_data['solicitud'],
                proveedor=serializer.validated_data['proveedor'],
                imagen=serializer.validated_data.get('imagen'),
                historial=serializer.validated_data.get('historial'),
                request=request,
            )
        except DomainException as exc:
            codigo_http = (
                status.HTTP_400_BAD_REQUEST
                if exc.code in ('INVALID_INPUT', 'INVALID_ROUTE')
                else status.HTTP_503_SERVICE_UNAVAILABLE
            )
            return Response(
                {'success': False, 'error': {'code': exc.code, 'message': exc.message}},
                status=codigo_http,
            )
        return Response({'success': True, 'data': resultado}, status=status.HTTP_200_OK)


class AgenteManualView(APIView):
    """GET /api/v1/agente/manual/ — Lista las secciones disponibles del manual técnico."""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        secciones = [
            {'id': s['id'], 'titulo': s['titulo'], 'categoria': s['categoria']}
            for s in cargar_manual()
        ]
        return Response({'success': True, 'data': {'secciones': secciones}}, status=status.HTTP_200_OK)
