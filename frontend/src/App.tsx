import React, { useEffect } from 'react';
import { BrowserRouter } from 'react-router-dom';
import { AuthProvider } from '@/modules/autenticacion/context/AuthContext';
import { Navbar } from '@/shared/components/Navbar';
import { AppRouter } from '@/routes/AppRouter';

export const App: React.FC = () => {
  useEffect(() => {
    let timer: number | undefined;
    const onScroll = () => {
      document.documentElement.classList.add('is-scrolling');
      window.clearTimeout(timer);
      timer = window.setTimeout(() => {
        document.documentElement.classList.remove('is-scrolling');
      }, 900);
    };
    window.addEventListener('scroll', onScroll, { passive: true, capture: true });
    return () => {
      window.removeEventListener('scroll', onScroll, true);
      window.clearTimeout(timer);
    };
  }, []);

  return (
    <BrowserRouter>
      <AuthProvider>
        <div style={{ display: 'flex', flexDirection: 'column', minHeight: '100vh' }}>
          <Navbar />
          <main style={{ flex: 1 }}>
            <AppRouter />
          </main>
        </div>
      </AuthProvider>
    </BrowserRouter>
  );
};

export default App;
