\getenv clave_aplicacion TALLER_DB_PASSWORD
SELECT format('CREATE ROLE taller LOGIN PASSWORD %L', :'clave_aplicacion')
WHERE NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'taller') \gexec
SELECT 'CREATE DATABASE taller OWNER taller'
WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = 'taller') \gexec
