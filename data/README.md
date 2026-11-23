# Datos

Se versionan solo los datos **derivados**. El jugada a jugada y el boxscore en bruto (`data/raw/`)
no se redistribuyen.

## `stints/acb_stints_<AAAA_AA>.parquet`

Un registro por *stint* (tramo con los mismos diez jugadores en pista) de los partidos de liga
regular que validan contra el boxscore.

| Columna | Significado |
|---|---|
| `game_id` | identificador del partido en acb.com |
| `periodo` | 1-4 cuartos, 5+ prórrogas |
| `inicio`, `fin` | segundos de juego transcurridos al empezar y al terminar el stint |
| `local`, `visitante` | lista con los 5 `player_id` en pista de cada equipo |
| `pts_local`, `pts_visitante` | puntos anotados en el stint |
| `fga_l`, `fta_l`, `oreb_l`, `tov_l` | tiros de campo, tiros libres, rebotes ofensivos (incluidos los de equipo) y pérdidas del local |
| `fga_v`, `fta_v`, `oreb_v`, `tov_v` | lo mismo para el visitante |

Las posesiones de un stint son la media de las de los dos equipos, estimadas con
`FGA + 0,44·FTA − OREB + TOV`.

## `stints/validacion_<AAAA_AA>.csv`

Una fila por partido descargado: `match_id`, `jornada`, `valido` y `motivo` del descarte
(`minutos:n`, `pm:n`, `margen:a!=b`, `cambios:a/b`, `sin PBP`), más el diagnóstico de la
reconstrucción.

## `stints/jugadores_<AAAA_AA>.csv`

`player_id`, `nombre`, `equipo` y `minutos` de cada jugador en los partidos descargados.

## Cobertura

| Temporada | Partidos | Validan |
|---|---:|---:|
| 2016/17 | 295 | 244 (82,7%) |
| 2017/18 | 327 | 245 (74,9%) |
| 2018/19 | 325 | 281 (86,5%) |
| 2019/20 | 235 | 190 (80,9%) |
| 2020/21 | 342 | 335 (98,0%) |
| 2021/22 | 306 | 299 (97,7%) |
| 2022/23 | 306 | 294 (96,1%) |
| 2023/24 | 306 | 303 (99,0%) |
| 2024/25 | 306 | 266 (86,9%) |
| 2025/26 | 306 | 306 (100%) |

La 2019/20 quedó incompleta por la pandemia y la 2020/21 tuvo 19 equipos. En la 2017/18 hay 43
partidos sin jugada a jugada. Los descartes son discrepancias de las propias fuentes (ver
`docs/metodo.md`), no un filtro por rendimiento.

## Procedencia

Basketmática, a partir del jugada a jugada y el boxscore publicados por acb.com. `player_id` es
el identificador de acb.com.

## Licencia y uso

No se concede licencia sobre los datos de origen. Comprueba los términos de uso de acb.com.
