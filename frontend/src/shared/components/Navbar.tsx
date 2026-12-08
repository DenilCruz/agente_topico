import React from 'react';
import { Link, NavLink, useNavigate } from 'react-router-dom';
import { useAuth } from '@/modules/autenticacion/hooks/useAuth';

export const Navbar: React.FC = () => {
  const { user, isAuthenticated, logout } = useAuth();
  const navigate = useNavigate();

  const handleLogout = () => {
    logout();
    navigate('/login');
  };

  return (
    <nav style={{
      display: 'flex',
      alignItems: 'center',
      justifyContent: 'space-between',
      padding: '1rem 2rem',
      backgroundColor: 'var(--bg-secondary)',
      borderBottom: '1px solid var(--border)'
    }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: '2rem' }}>
        <h2 style={{ fontSize: '1.25rem', color: 'var(--primary)' }}>RedSolve</h2>
        {isAuthenticated && (
          <div style={{ display: 'flex', gap: '1.5rem', alignItems: 'center' }}>
            {[
              { to: '/agente', label: 'Agente IA' },
              { to: '/reportes', label: 'Reportes' },
              { to: '/nlp', label: 'NLP' },
              { to: '/logs', label: 'Logs' },
            ].map((item) => (
              <NavLink
                key={item.to}
                to={item.to}
                style={({ isActive }) => ({
                  color: isActive ? 'var(--text-primary)' : 'var(--text-secondary)',
                  paddingBottom: '4px',
                  borderBottom: isActive ? '2px solid var(--text-primary)' : '2px solid transparent',
                  fontWeight: isActive ? 500 : 400,
                })}
              >
                {item.label}
              </NavLink>
            ))}
          </div>
        )}
      </div>

      <div>
        {isAuthenticated ? (
          <div style={{ display: 'flex', alignItems: 'center', gap: '1rem' }}>
            <span style={{ fontSize: '0.875rem', color: 'var(--text-secondary)' }}>
              {user?.username} ({user?.role})
            </span>
            <button
              onClick={handleLogout}
              style={{
                backgroundColor: 'transparent',
                border: '1px solid var(--border)',
                borderRadius: '2px',
                color: 'var(--text-primary)',
              }}
            >
              Cerrar Sesión
            </button>
          </div>
        ) : (
          <Link to="/login">
            <button style={{ backgroundColor: 'var(--primary)', color: '#fff' }}>
              Iniciar Sesión
            </button>
          </Link>
        )}
      </div>
    </nav>
  );
};
