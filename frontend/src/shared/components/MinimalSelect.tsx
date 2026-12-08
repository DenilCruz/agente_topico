import React, { useEffect, useRef, useState } from 'react';

export interface MinimalSelectOption {
  value: string;
  label: string;
}

interface MinimalSelectProps {
  value: string;
  options: MinimalSelectOption[];
  onChange: (value: string) => void;
  disabled?: boolean;
  ariaLabel?: string;
  align?: 'left' | 'right';
  dropUp?: boolean;
}

export const MinimalSelect: React.FC<MinimalSelectProps> = ({
  value,
  options,
  onChange,
  disabled = false,
  ariaLabel,
  align = 'left',
  dropUp = false,
}) => {
  const [abierto, setAbierto] = useState(false);
  const wrapRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    const cerrarAlClick = (e: MouseEvent) => {
      if (wrapRef.current && !wrapRef.current.contains(e.target as Node)) {
        setAbierto(false);
      }
    };
    const cerrarAlEscape = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setAbierto(false);
    };
    document.addEventListener('mousedown', cerrarAlClick);
    document.addEventListener('keydown', cerrarAlEscape);
    return () => {
      document.removeEventListener('mousedown', cerrarAlClick);
      document.removeEventListener('keydown', cerrarAlEscape);
    };
  }, []);

  const seleccionada = options.find((o) => o.value === value) || options[0];

  return (
    <div className="minimal-select-wrap" ref={wrapRef}>
      <button
        type="button"
        className="minimal-select-btn"
        aria-haspopup="listbox"
        aria-expanded={abierto}
        aria-label={ariaLabel}
        disabled={disabled}
        onClick={() => !disabled && setAbierto((v) => !v)}
      >
        <span>{seleccionada ? seleccionada.label : ''}</span>
        <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
          <path d="M6 9l6 6 6-6" />
        </svg>
      </button>
      {abierto && !disabled && (
        <div
          className={`minimal-select-menu ${align === 'right' ? 'align-right' : ''} ${dropUp ? 'drop-up' : ''}`}
          role="listbox"
          aria-label={ariaLabel}
        >
          {options.map((op) => (
            <button
              key={op.value}
              type="button"
              role="option"
              aria-selected={op.value === value}
              className={`minimal-select-opcion ${op.value === value ? 'activa' : ''}`}
              onClick={() => {
                onChange(op.value);
                setAbierto(false);
              }}
            >
              {op.label}
            </button>
          ))}
        </div>
      )}
    </div>
  );
};
