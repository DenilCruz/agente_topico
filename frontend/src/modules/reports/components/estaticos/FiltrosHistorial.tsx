import { MinimalSelect } from '@/shared/components/MinimalSelect';
import { useHistorialReportes } from '../../hooks/useHistorialReportes';
type Historial = ReturnType<typeof useHistorialReportes>;
export function FiltrosHistorial({ datos }: { datos: Historial }) {
  const { filters, opciones, updateFilters } = datos;
  return <div className="reporte-filtros">
    <label>Estado<MinimalSelect
      value={filters.estado || ''}
      ariaLabel="Estado"
      options={[
        { value: '', label: 'Todos los estados' },
        ...opciones.estados.map((v) => ({ value: v, label: v })),
      ]}
      onChange={(val) => updateFilters({ estado: val || undefined })}
    /></label>
    <label>Prioridad<MinimalSelect
      value={filters.prioridad || ''}
      ariaLabel="Prioridad"
      options={[
        { value: '', label: 'Todas las prioridades' },
        ...opciones.prioridades.map((v) => ({ value: v, label: v })),
      ]}
      onChange={(val) => updateFilters({ prioridad: val || undefined })}
    /></label>
    <label>Desde<input type="date" value={filters.fechaInicio || ''} max={filters.fechaFin}
      onChange={e => updateFilters({ fechaInicio: e.target.value || undefined })} /></label>
    <label>Hasta<input type="date" value={filters.fechaFin || ''} min={filters.fechaInicio}
      onChange={e => updateFilters({ fechaFin: e.target.value || undefined })} /></label>
    <button onClick={() => updateFilters({ estado: undefined, prioridad: undefined, fechaInicio: undefined, fechaFin: undefined })}>Limpiar filtros</button>
  </div>;
}
