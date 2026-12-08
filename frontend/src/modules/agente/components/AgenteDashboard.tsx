import React, { ChangeEvent, FormEvent, useEffect, useRef, useState } from 'react';
import { renderMarkdown } from '@/modules/reports/utils/markdown';
import { MinimalSelect } from '@/shared/components/MinimalSelect';
import { agenteApi } from '../services/agenteApi';
import { MensajeChatAgente, ProveedorIA, RespuestaAgente } from '../types/agente.types';
import '../styles/agente.css';

const MODELOS_LLM = [
  { value: 'gemini', label: 'Gemini' },
  { value: 'groq', label: 'Groq' },
  { value: 'deepseek', label: 'DeepSeek' },
];

const STORAGE_KEY_MENSAJES = 'mired_agente_mensajes_v1';
const STORAGE_KEY_TRAZA = 'mired_agente_traza_v1';

const cargarMensajesGuardados = (): MensajeChatAgente[] => {
  try {
    const raw = sessionStorage.getItem(STORAGE_KEY_MENSAJES);
    return raw ? JSON.parse(raw) : [];
  } catch {
    return [];
  }
};

const cargarTrazaGuardada = (): RespuestaAgente | null => {
  try {
    const raw = sessionStorage.getItem(STORAGE_KEY_TRAZA);
    return raw ? JSON.parse(raw) : null;
  } catch {
    return null;
  }
};

export const AgenteDashboard: React.FC = () => {
  const [solicitud, setSolicitud] = useState('');
  const [proveedor, setProveedor] = useState<ProveedorIA>('gemini');
  const [enviando, setEnviando] = useState(false);
  const [mensajes, setMensajes] = useState<MensajeChatAgente[]>(cargarMensajesGuardados);
  const [trazaActiva, setTrazaActiva] = useState<RespuestaAgente | null>(cargarTrazaGuardada);
  const [imagen, setImagen] = useState<string | null>(null);
  const [nombreImagen, setNombreImagen] = useState('');
  const [errorImagen, setErrorImagen] = useState('');
  const [trazaAbierta, setTrazaAbierta] = useState(true);
  const [animandoId, setAnimandoId] = useState<string | null>(null);
  const [caracteresVisibles, setCaracteresVisibles] = useState(0);
  const [pasoTraza, setPasoTraza] = useState(99);
  const [copiadoId, setCopiadoId] = useState<string | null>(null);
  const [editandoId, setEditandoId] = useState<string | null>(null);
  const [textoEdicion, setTextoEdicion] = useState('');
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const textareaRef = useRef<HTMLTextAreaElement | null>(null);
  const mensajesFinRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    const el = textareaRef.current;
    if (!el) return;
    el.style.height = 'auto';
    el.style.height = `${Math.min(el.scrollHeight, 96)}px`;
  }, [solicitud]);

  useEffect(() => {
    mensajesFinRef.current?.scrollIntoView({ behavior: 'smooth', block: 'end' });
  }, [mensajes, enviando]);

  useEffect(() => {
    if (!animandoId) return;
    const objetivo = mensajes.find((m) => m.id === animandoId);
    if (!objetivo || !objetivo.texto) {
      setAnimandoId(null);
      return;
    }
    const total = objetivo.texto.length;
    if (caracteresVisibles >= total) {
      setAnimandoId(null);
      return;
    }
    const timer = window.setTimeout(() => {
      const paso = Math.max(8, Math.ceil(total / 45));
      setCaracteresVisibles((prev) => Math.min(total, prev + paso));
      mensajesFinRef.current?.scrollIntoView({ behavior: 'auto', block: 'end' });
    }, 18);
    return () => window.clearTimeout(timer);
  }, [animandoId, caracteresVisibles, mensajes]);

  useEffect(() => {
    if (pasoTraza >= 5) return;
    const timer = window.setTimeout(() => {
      setPasoTraza((prev) => prev + 1);
    }, 140);
    return () => window.clearTimeout(timer);
  }, [pasoTraza]);

  useEffect(() => {
    try {
      // Omitimos el base64 de imágenes al persistir para no agotar la cuota del navegador
      const sinBinarios = mensajes.slice(-20).map(({ imagen: _img, ...resto }) => resto);
      sessionStorage.setItem(STORAGE_KEY_MENSAJES, JSON.stringify(sinBinarios));
    } catch {
      // Ignorar si el navegador bloquea storage
    }
  }, [mensajes]);

  useEffect(() => {
    try {
      if (trazaActiva) {
        sessionStorage.setItem(STORAGE_KEY_TRAZA, JSON.stringify(trazaActiva));
      } else {
        sessionStorage.removeItem(STORAGE_KEY_TRAZA);
      }
    } catch {
      // Ignorar si el navegador bloquea storage
    }
  }, [trazaActiva]);

  const manejarArchivo = (e: ChangeEvent<HTMLInputElement>) => {
    setErrorImagen('');
    const archivo = e.target.files?.[0];
    if (!archivo) return;
    if (!['image/png', 'image/jpeg', 'image/webp'].includes(archivo.type)) {
      setErrorImagen('Formato no soportado. Usa PNG, JPG o WEBP.');
      return;
    }
    if (archivo.size > 4 * 1024 * 1024) {
      setErrorImagen('La imagen supera el máximo de 4 MB.');
      return;
    }
    const lector = new FileReader();
    lector.onload = () => {
      setImagen(typeof lector.result === 'string' ? lector.result : null);
      setNombreImagen(archivo.name);
      if (proveedor !== 'gemini') setProveedor('gemini');
    };
    lector.readAsDataURL(archivo);
  };

  const limpiarImagen = () => {
    setImagen(null);
    setNombreImagen('');
    setErrorImagen('');
    if (fileInputRef.current) fileInputRef.current.value = '';
  };

  const enviar = async (textoEnviar: string) => {
    const limpio = textoEnviar.trim();
    if (limpio.length < 2 || enviando) return;

    const imagenActual = imagen;
    const historialPrevio = mensajes
      .filter((m) => !m.error && m.texto.trim())
      .slice(-8)
      .map((m) => ({ autor: m.autor, texto: m.texto.slice(0, 2000) }));

    const idUsuario = `u-${Date.now()}`;
    setMensajes((prev) => [
      ...prev,
      { id: idUsuario, autor: 'usuario', texto: limpio, ...(imagenActual ? { imagen: imagenActual } : {}) },
    ]);
    setSolicitud('');
    limpiarImagen();
    setEnviando(true);

    try {
      const data = await agenteApi.ejecutar(limpio, proveedor, imagenActual, historialPrevio);
      setPasoTraza(1);
      setTrazaActiva(data);
      const idAgente = `a-${Date.now()}`;
      setCaracteresVisibles(0);
      setAnimandoId(idAgente);
      setMensajes((prev) => [
        ...prev,
        { id: idAgente, autor: 'agente', texto: data.respuesta, traza: data },
      ]);
    } catch (err: any) {
      const detalle =
        err?.response?.data?.error?.message ||
        err?.response?.data?.error?.details?.imagen?.[0] ||
        'No se pudo contactar al agente.';
      setMensajes((prev) => [
        ...prev,
        { id: `e-${Date.now()}`, autor: 'agente', texto: '', error: detalle },
      ]);
    } finally {
      setEnviando(false);
    }
  };

  const copiarTexto = async (id: string, texto: string) => {
    try {
      await navigator.clipboard.writeText(texto);
      setCopiadoId(id);
      window.setTimeout(() => setCopiadoId((prev) => (prev === id ? null : prev)), 1500);
    } catch {
      // Ignorar si el navegador bloquea el portapapeles
    }
  };

  const guardarEdicion = async (idMensaje: string) => {
    const limpio = textoEdicion.trim();
    if (limpio.length < 2 || enviando) return;
    const indice = mensajes.findIndex((m) => m.id === idMensaje);
    if (indice === -1) return;

    const imagenOriginal = mensajes[indice].imagen || null;
    const mensajesPrevios = mensajes.slice(0, indice);
    const historialPrevio = mensajesPrevios
      .filter((m) => !m.error && m.texto.trim())
      .slice(-8)
      .map((m) => ({ autor: m.autor, texto: m.texto.slice(0, 2000) }));

    setEditandoId(null);
    setTextoEdicion('');
    setMensajes([
      ...mensajesPrevios,
      { id: `u-${Date.now()}`, autor: 'usuario', texto: limpio, ...(imagenOriginal ? { imagen: imagenOriginal } : {}) },
    ]);
    setEnviando(true);

    try {
      const data = await agenteApi.ejecutar(limpio, proveedor, imagenOriginal, historialPrevio);
      setPasoTraza(1);
      setTrazaActiva(data);
      const idAgente = `a-${Date.now()}`;
      setCaracteresVisibles(0);
      setAnimandoId(idAgente);
      setMensajes((prev) => [
        ...prev,
        { id: idAgente, autor: 'agente', texto: data.respuesta, traza: data },
      ]);
    } catch (err: any) {
      const detalle =
        err?.response?.data?.error?.message ||
        err?.response?.data?.error?.details?.imagen?.[0] ||
        'No se pudo contactar al agente.';
      setMensajes((prev) => [
        ...prev,
        { id: `e-${Date.now()}`, autor: 'agente', texto: '', error: detalle },
      ]);
    } finally {
      setEnviando(false);
    }
  };

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    enviar(solicitud);
  };

  return (
    <main className="agente-pagina">
      <section className={`agente-grid ${trazaAbierta ? 'con-sidebar' : ''}`}>
        <aside className="agente-panel agente-sidebar" aria-hidden={!trazaAbierta}>
          <div className="agente-sidebar-interior">
            <div className="agente-sidebar-cabecera">
              <h3 style={{ margin: 0 }}>Traza de ejecución</h3>
              <button
                type="button"
                className="agente-btn-secundario agente-btn-compacto"
                onClick={() => setTrazaAbierta(false)}
                aria-expanded={trazaAbierta}
                title="Ocultar panel de traza"
              >
                <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
                  <rect x="3" y="3" width="18" height="18" rx="1" />
                  <path d="M9 3v18" />
                </svg>
                Ocultar
              </button>
            </div>
            <div className="agente-sidebar-contenido">
              {enviando ? (
              <div className="agente-traza-bloque">
                <div className="agente-pensando" aria-label="Cargando traza">
                  <span className="agente-pensando-puntos" aria-hidden="true">
                    <span />
                    <span />
                    <span />
                  </span>
                </div>
              </div>
            ) : !trazaActiva ? (
              <p style={{ color: 'var(--text-secondary)', fontSize: '0.88rem' }}>
                Sin consultas aún.
              </p>
            ) : (
              <>
                {pasoTraza >= 1 && (
                  <div className="agente-traza-bloque">
                    <h4>Ruta seleccionada</h4>
                    <span className="agente-badge">{trazaActiva.ruta}</span>
                  </div>
                )}

                {pasoTraza >= 2 && trazaActiva.diagnostico_nlp && (
                  <div className="agente-traza-bloque">
                    <h4>Clasificador NLP</h4>
                    <p style={{ margin: 0 }}>
                      Categoría: <strong>{trazaActiva.diagnostico_nlp.categoria_predecida}</strong>
                    </p>
                    <p style={{ margin: '0.25rem 0 0' }}>
                      Confianza: <strong>{(trazaActiva.diagnostico_nlp.probabilidad * 100).toFixed(1)}%</strong> ·{' '}
                      {trazaActiva.diagnostico_nlp.tiempo_inferencia_ms} ms
                    </p>
                  </div>
                )}

                {pasoTraza >= 3 && (
                  <div className="agente-traza-bloque">
                    <h4>Herramientas ejecutadas ({trazaActiva.herramientas_ejecutadas.length})</h4>
                    {trazaActiva.herramientas_ejecutadas.length === 0 ? (
                      <p style={{ margin: 0, color: 'var(--text-secondary)' }}>Ninguna herramienta invocada en esta ruta.</p>
                    ) : (
                      trazaActiva.herramientas_ejecutadas.map((h, i) => (
                        <div key={i} className="agente-herramienta">
                          <strong>{h.herramienta}</strong> · <span>{h.estado}</span>
                        </div>
                      ))
                    )}
                  </div>
                )}

                {pasoTraza >= 4 && trazaActiva.secciones_citadas.length > 0 && (
                  <div className="agente-traza-bloque">
                    <h4>Manual técnico citado</h4>
                    <ul style={{ margin: 0, paddingLeft: '1.1rem' }}>
                      {trazaActiva.secciones_citadas.map((s) => (
                        <li key={s.id}>{s.titulo}</li>
                      ))}
                    </ul>
                  </div>
                )}

                {pasoTraza >= 5 && trazaActiva.errores.length > 0 && (
                  <div className="agente-error">
                    {trazaActiva.errores.map((err, idx) => (
                      <div key={idx}>
                        <strong>{err.codigo}:</strong> {err.detalle}
                      </div>
                    ))}
                  </div>
                )}
              </>
              )}
            </div>
            {mensajes.length > 0 && (
              <div className="agente-sidebar-pie">
                <button
                  type="button"
                  className="agente-btn-secundario agente-btn-limpiar"
                  onClick={() => {
                    setMensajes([]);
                    setTrazaActiva(null);
                    sessionStorage.removeItem(STORAGE_KEY_MENSAJES);
                    sessionStorage.removeItem(STORAGE_KEY_TRAZA);
                  }}
                  disabled={enviando}
                >
                  Limpiar chat
                </button>
              </div>
            )}
          </div>
        </aside>

        <div className="agente-panel agente-chat-panel">
          {!trazaAbierta && (
            <div className="agente-chat-cabecera">
              <button
                type="button"
                className="agente-btn-icono agente-btn-mostrar-sidebar"
                onClick={() => setTrazaAbierta(true)}
                aria-expanded={trazaAbierta}
                aria-label="Mostrar panel de traza"
                title="Mostrar panel de traza"
              >
                <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
                  <rect x="3" y="3" width="18" height="18" rx="1" />
                  <path d="M9 3v18" />
                </svg>
              </button>
            </div>
          )}
          {mensajes.length === 0 ? (
            <div className="agente-bienvenida">
              <h2>¿Por dónde empezamos?</h2>
            </div>
          ) : (
            <div className="agente-mensajes">
              {mensajes.map((msg) => (
                <div
                  key={msg.id}
                  className={`agente-msg ${msg.autor === 'usuario' ? 'agente-msg-usuario' : 'agente-msg-agente'} ${editandoId === msg.id ? 'editando' : ''}`}
                >
                  <div className="agente-msg-cabecera">
                    <span className="agente-msg-autor">{msg.autor === 'usuario' ? 'Tú' : 'Agente IA'}</span>
                    {!msg.error && editandoId !== msg.id && (
                      <div className="agente-msg-acciones">
                        <button
                          type="button"
                          className="agente-msg-accion"
                          title="Copiar"
                          aria-label="Copiar mensaje"
                          onClick={() => void copiarTexto(msg.id, msg.texto)}
                        >
                          {copiadoId === msg.id ? (
                            <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="var(--primary)" strokeWidth="2.2" aria-hidden="true">
                              <path d="M20 6L9 17l-5-5" />
                            </svg>
                          ) : (
                            <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
                              <rect x="9" y="9" width="13" height="13" rx="1" />
                              <path d="M5 15H4a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1h10a1 1 0 0 1 1 1v1" />
                            </svg>
                          )}
                        </button>
                        {msg.autor === 'usuario' && (
                          <button
                            type="button"
                            className="agente-msg-accion"
                            title="Editar"
                            aria-label="Editar mensaje"
                            disabled={enviando}
                            onClick={() => {
                              setEditandoId(msg.id);
                              setTextoEdicion(msg.texto);
                            }}
                          >
                            <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
                              <path d="M12 20h9" />
                              <path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4Z" />
                            </svg>
                          </button>
                        )}
                      </div>
                    )}
                  </div>
                  {msg.error ? (
                    <p className="agente-error">{msg.error}</p>
                  ) : msg.autor === 'usuario' ? (
                    editandoId === msg.id ? (
                      <div className="agente-edicion">
                        <textarea
                          rows={Math.max(2, Math.min(6, textoEdicion.split('\n').length))}
                          value={textoEdicion}
                          maxLength={2000}
                          autoFocus
                          onChange={(e) => setTextoEdicion(e.target.value)}
                          onKeyDown={(e) => {
                            if (e.key === 'Enter' && !e.shiftKey) {
                              e.preventDefault();
                              void guardarEdicion(msg.id);
                            } else if (e.key === 'Escape') {
                              setEditandoId(null);
                              setTextoEdicion('');
                            }
                          }}
                          disabled={enviando}
                        />
                        <div className="agente-edicion-acciones">
                          <button
                            type="button"
                            className="agente-btn-secundario"
                            onClick={() => {
                              setEditandoId(null);
                              setTextoEdicion('');
                            }}
                            disabled={enviando}
                          >
                            Cancelar
                          </button>
                          <button
                            type="button"
                            className="agente-btn-guardar"
                            disabled={enviando || textoEdicion.trim().length < 2}
                            onClick={() => void guardarEdicion(msg.id)}
                          >
                            Enviar
                          </button>
                        </div>
                      </div>
                    ) : (
                      <>
                        <p style={{ margin: 0, whiteSpace: 'pre-wrap' }}>{msg.texto}</p>
                        {msg.imagen && <img src={msg.imagen} alt="Captura adjunta" className="agente-msg-imagen" />}
                      </>
                    )
                  ) : (
                    <div>
                      {renderMarkdown(
                        msg.id === animandoId ? msg.texto.slice(0, caracteresVisibles) : msg.texto
                      )}
                    </div>
                  )}
                </div>
              ))}
              {enviando && (
                <div className="agente-msg agente-msg-agente" role="status" aria-live="polite" aria-label="Cargando respuesta">
                  <span className="agente-msg-autor">Agente IA</span>
                  <div className="agente-pensando">
                    <span className="agente-pensando-puntos" aria-hidden="true">
                      <span />
                      <span />
                      <span />
                    </span>
                  </div>
                </div>
              )}
              <div ref={mensajesFinRef} />
            </div>
          )}

          <form className="agente-form" onSubmit={handleSubmit}>
            {imagen && (
              <div className="agente-adjunto-preview">
                <img src={imagen} alt="Vista previa" />
                <span style={{ fontSize: '0.82rem', flex: 1 }}>{nombreImagen}</span>
                <button type="button" className="agente-btn-secundario" onClick={limpiarImagen} disabled={enviando}>
                  Quitar
                </button>
              </div>
            )}
            {errorImagen && <p className="agente-error" style={{ margin: 0 }}>{errorImagen}</p>}
            <input
              ref={fileInputRef}
              type="file"
              accept="image/png,image/jpeg,image/webp"
              onChange={manejarArchivo}
              style={{ display: 'none' }}
            />
            <div className="agente-composer">
              <button
                type="button"
                className="agente-btn-icono"
                aria-label="Adjuntar captura"
                title="Adjuntar captura"
                onClick={() => fileInputRef.current?.click()}
                disabled={enviando}
              >
                <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
                  <path d="M21.44 11.05l-9.19 9.19a6 6 0 0 1-8.49-8.49l9.19-9.19a4 4 0 0 1 5.66 5.66l-9.2 9.19a2 2 0 0 1-2.83-2.83l8.49-8.48" />
                </svg>
              </button>
              <textarea
                ref={textareaRef}
                rows={1}
                placeholder="Describe la falla o pega las salidas del CLI..."
                value={solicitud}
                onChange={(e) => setSolicitud(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === 'Enter' && !e.shiftKey) {
                    e.preventDefault();
                    enviar(solicitud);
                  }
                }}
                maxLength={2000}
                disabled={enviando}
              />
              <div className="agente-composer-acciones">
                <MinimalSelect
                  value={proveedor}
                  options={MODELOS_LLM}
                  onChange={(val) => setProveedor(val as ProveedorIA)}
                  ariaLabel="Modelo LLM"
                  align="right"
                  dropUp={mensajes.length > 0}
                />
                <button
                  type="submit"
                  className="agente-btn-enviar"
                  aria-label="Enviar al Agente"
                  title="Enviar al Agente"
                  disabled={enviando || solicitud.trim().length < 2}
                >
                  <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" aria-hidden="true">
                    <path d="M12 19V5M5 12l7-7 7 7" />
                  </svg>
                </button>
              </div>
            </div>
          </form>
        </div>
      </section>
    </main>
  );
};
