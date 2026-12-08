from django.urls import path
from modules.agente.api.views import AgenteEjecutarView, AgenteManualView

urlpatterns = [
    path('ejecutar', AgenteEjecutarView.as_view(), name='agente-ejecutar-noslash'),
    path('ejecutar/', AgenteEjecutarView.as_view(), name='agente-ejecutar'),
    path('manual', AgenteManualView.as_view(), name='agente-manual-noslash'),
    path('manual/', AgenteManualView.as_view(), name='agente-manual'),
]
