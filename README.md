# RAPM de la ACB

Real Adjusted Plus-Minus (RAPM) de la Liga Endesa: el impacto de cada jugador en el margen del
equipo por cada 100 posesiones, ajustado por quién le acompaña y quién tiene enfrente. Se estima
con regresión *ridge* sobre los *stints* (tramos con los mismos diez jugadores en pista) del
jugada a jugada de acb.com, de la 2016/17 a la 2025/26.

- **Método y particularidades de los datos:** [`docs/metodo.md`](docs/metodo.md)
- **Datos derivados y su diccionario:** [`data/README.md`](data/README.md)
- **Cifras:** [`outputs/resultados.json`](outputs/resultados.json), tablas en `outputs/tablas/`

## Resultado en tres líneas

- **Datos.** 2.763 de 3.054 partidos (90,5%) reconstruidos y validados contra el boxscore oficial.
  Modelo principal: 2023/24 a 2025/26, 875 partidos y 590 jugadores; λ = 3.000.
- **Validación.** Estimado con las 3 temporadas previas y evaluado en la siguiente (7 temporadas
  de prueba, 1.993 partidos), el RAPM predice mejor el margen que el +/- bruto: r² 0,46% frente
  a 0,26% (diferencia +0,19 pp, IC90% de +0,14 a +0,25). También supera al APM (0,14%) y al
  on/off (0,03%). El efecto absoluto es pequeño: el margen de un *stint* es casi todo azar.
- **Ranking.** Solo 49 de los 160 jugadores con 1.500 posesiones o más tienen un intervalo al 90%
  que excluya el cero. Los intervalos no corrigen el efecto de selección en el top.

## Reproducir

Requiere Python 3.12 y [uv](https://docs.astral.sh/uv/). El análisis parte de los *stints*
incluidos en `data/stints/`, así que no hace falta descargar nada:

```bash
make setup      # uv sync
make analisis   # tablas, figuras y resultados.json (≈ 2 min; semilla fija)
make test
```

Para regenerar los *stints* desde acb.com (acceso manual y moderado: una petición cada 2,5 s,
con caché en `data/raw/`, ≈ 25 min por temporada):

```bash
make descargar TEMPORADA=2025_26   # o ./scripts/descargar_todas.sh
make stints TEMPORADA=2025_26      # PBP -> stints validados contra el boxscore
```

## Estructura

```
data/stints/       stints derivados, validación por partido y jugadores (se versionan)
data/raw/          jugada a jugada y boxscores en bruto (no se versionan)
docs/metodo.md     método, particularidades del PBP, posesiones y cobertura
outputs/           figuras, tablas y resultados.json
scripts/           descargar.py, descargar_todas.sh, construir_stints.py, analisis.py
src/rapm/          pbp, stints, boxscore, modelo, validacion, incertidumbre, graficos
tests/
```

## Licencia

Código MIT (`LICENSE`). Los datos proceden de acb.com y no se licencian aquí: ver
`data/README.md`.
