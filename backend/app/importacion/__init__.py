"""Importación de datos desde otras bases de datos.

- ``fuentes``: lectura de la base de origen (PostgreSQL, MySQL/MariaDB, SQL Server,
  SQLite, Access .mdb/.accdb o una carpeta de CSV).
- ``mapeo``: qué tabla y columna de origen alimenta cada campo de destino, con
  sugerencia automática y la plantilla de la aplicación Access anterior.
- ``motor``: validación y carga en PostgreSQL con informe de incidencias.
"""
