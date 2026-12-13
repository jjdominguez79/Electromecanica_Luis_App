-- Transición de un volumen creado por el Compose antiguo.
-- Leer la nueva clave del contenedor sin pasarla como argumento de psql.
\getenv nueva_clave POSTGRES_PASSWORD
SELECT format('ALTER ROLE %I PASSWORD %L', current_user, :'nueva_clave') \gexec
