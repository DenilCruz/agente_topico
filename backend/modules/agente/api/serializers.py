from rest_framework import serializers

PREFIJOS_IMAGEN = (
    'data:image/png;base64,',
    'data:image/jpeg;base64,',
    'data:image/jpg;base64,',
    'data:image/webp;base64,',
)
MAX_IMAGEN_CHARS = 5_500_000


class HistorialMensajeSerializer(serializers.Serializer):
    autor = serializers.ChoiceField(choices=['usuario', 'agente'])
    texto = serializers.CharField(max_length=2000, trim_whitespace=True)


class AgenteSolicitudSerializer(serializers.Serializer):
    solicitud = serializers.CharField(min_length=2, max_length=2000, trim_whitespace=True)
    proveedor = serializers.ChoiceField(choices=['gemini', 'groq', 'deepseek'], default='gemini')
    imagen = serializers.CharField(required=False, allow_blank=True, allow_null=True)
    historial = HistorialMensajeSerializer(many=True, required=False, default=list)

    def validate_historial(self, valor):
        return valor[-10:]

    def validate_imagen(self, valor):
        if not valor:
            return None
        if not valor.startswith(PREFIJOS_IMAGEN):
            raise serializers.ValidationError('Formato de imagen no válido. Usa PNG, JPG o WEBP.')
        if len(valor) > MAX_IMAGEN_CHARS:
            raise serializers.ValidationError('La imagen supera el tamaño máximo permitido (4 MB).')
        return valor

    def validate(self, attrs):
        if attrs.get('imagen') and attrs.get('proveedor') != 'gemini':
            raise serializers.ValidationError({'imagen': ['La carga de imágenes solo está disponible con Gemini.']})
        return attrs
