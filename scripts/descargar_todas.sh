#!/usr/bin/env bash
# Descarga en cadena las temporadas indicadas (por defecto, de la más reciente a la más antigua).
# Se corta si la API rechaza las peticiones (código 2). Lo descargado queda en caché.
cd "$(dirname "$0")/.." || exit 1
mkdir -p logs
TEMPORADAS=${*:-"2024_25 2023_24 2022_23 2021_22 2020_21 2019_20 2018_19 2017_18 2016_17"}
for s in $TEMPORADAS; do
  uv run --extra descarga python scripts/descargar.py "$s" > "logs/descarga_$s.log" 2>&1
  rc=$?
  echo "$(date +%H:%M) $s rc=$rc: $(tail -1 "logs/descarga_$s.log")" >> logs/cadena.log
  if [ $rc -eq 2 ]; then echo "CADENA PARADA en $s" >> logs/cadena.log; exit 2; fi
done
echo "CADENA TERMINADA" >> logs/cadena.log
