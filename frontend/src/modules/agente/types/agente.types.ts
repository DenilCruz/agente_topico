export type ProveedorIA = 'gemini' | 'groq' | 'deepseek';

export interface DiagnosticoNlpAgente {
  categoria_predecida: string;
  probabilidad: number;
  tiempo_inferencia_ms: number;
}

export interface SeccionCitada {
  id: string;
  titulo: string;
}

export interface HerramientaEjecutada {
  herramienta: string;
  argumentos: Record<string, unknown>;
  estado: 'OK' | 'ERROR';
  resultado?: unknown;
  error?: string;
}

export interface ErrorAgente {
  herramienta: string;
  codigo: string;
  detalle: string;
}

export interface RespuestaAgente {
  respuesta: string;
  ruta: 'INCIDENTE_TECNICO' | 'CONSULTA_DOCUMENTAL' | 'SOLICITUD_INCOMPLETA' | 'FUERA_DE_ALCANCE';
  proveedor: ProveedorIA;
  modelo: string;
  diagnostico_nlp: DiagnosticoNlpAgente | null;
  secciones_citadas: SeccionCitada[];
  herramientas_ejecutadas: HerramientaEjecutada[];
  errores: ErrorAgente[];
}

export interface HistorialMensaje {
  autor: 'usuario' | 'agente';
  texto: string;
}

export interface MensajeChatAgente {
  id: string;
  autor: 'usuario' | 'agente';
  texto: string;
  imagen?: string;
  traza?: RespuestaAgente;
  error?: string;
}
