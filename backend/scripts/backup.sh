#!/usr/bin/env sh
# Copia de seguridad de la base de datos del taller (formato personalizado de pg_dump).
# Uso: ./scripts/backup.sh [carpeta_destino]   (por defecto ./backups)
# Requiere el docker-compose del repositorio en marcha. Conserva 30 días de copias.
set -eu
DESTINO="${1:-backups}"
mkdir -p "$DESTINO"
FICHERO="$DESTINO/taller-$(date +%Y%m%d-%H%M).dump"
docker compose exec -T db pg_dump -U taller -d taller -Fc > "$FICHERO"
find "$DESTINO" -name 'taller-*.dump' -mtime +30 -delete
echo "Copia creada: $FICHERO"
