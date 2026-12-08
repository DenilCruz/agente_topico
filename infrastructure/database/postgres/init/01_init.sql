-- Inicialización idempotente para la base de datos de Mi Red.
-- Las tablas de negocio (usuarios, dispositivos, tickets, audit_logs) y las tablas
-- administradas por Django se crean mediante:
--   python backend/manage.py migrate
--   python backend/manage.py preparar_base
-- o restaurando un respaldo desde Supabase.
SELECT 1;
