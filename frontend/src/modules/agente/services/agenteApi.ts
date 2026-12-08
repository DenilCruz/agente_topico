import { httpClient } from '@/shared/http/client';
import { ApiResponse } from '@/shared/types/common.types';
import { HistorialMensaje, ProveedorIA, RespuestaAgente } from '../types/agente.types';

export const agenteApi = {
  ejecutar: async (
    solicitud: string,
    proveedor: ProveedorIA = 'gemini',
    imagen?: string | null,
    historial: HistorialMensaje[] = []
  ): Promise<RespuestaAgente> => {
    const res = await httpClient.post<ApiResponse<RespuestaAgente>>('/agente/ejecutar/', {
      solicitud,
      proveedor,
      ...(imagen ? { imagen } : {}),
      ...(historial.length ? { historial } : {}),
    });
    return res.data.data;
  },
};
