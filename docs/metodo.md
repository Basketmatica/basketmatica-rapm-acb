# Método (borrador)

## Fuente

Jugada a jugada de `api2.acb.com/api/matchdata/PlayByPlay/play-by-play?matchId={id}`, el mismo JSON
que pinta `live.acb.com/es/partidos/{id}/jugadas`. Cobertura comprobada: 2016/17 a 2025/26 con el
mismo esquema (la 2015/16 viene vacía). Boxscore oficial en `matchdata/Result/boxscores`.

## Códigos de `playType`

No están documentados. Se dedujeron contrastando cada evento con el cambio que provoca en
`playerStats` (4 temporadas de muestra), y la reconstrucción de quintetos se valida contra el
boxscore.

| Código | Evento |
|---|---|
| 599 | titular (Q1) |
| 112 / 115 | entra / sale |
| 92 / 96 | tiro libre anotado / fallado |
| 93, 100 | canasta de 2 |
| 94 | triple |
| 97, 533 | fallo de 2 |
| 98 | fallo de 3 |
| 101 / 104 | rebote ofensivo / defensivo |
| 106 | pérdida |

Los eventos se ordenan por `order`. `minute`/`second` son el tiempo restante del periodo.

## Stints

Un stint son los intervalos con los mismos 10 jugadores. Se parte en cada cambio y en cada final
de periodo. Los puntos salen de la diferencia de marcador entre eventos. Las posesiones se
estiman por stint con `FGA + 0,44·FTA − OREB + TOV` (aproximación: los eventos de equipo sin
jugador, como rebotes de equipo, no se cuentan).

## Validación

Cada partido se compara con su boxscore: minutos de cada jugador (±30 s) y +/- exacto. Los
partidos que no cuadran se excluyen y se informa de la cobertura por temporada.

## Particularidades del PBP (verificadas)

- **Lado de cada jugador.** En la 2019/20 los diez titulares vienen marcados como locales. El
  lado de cada jugador sale del boxscore (`boxscore.lados`), que manda sobre el campo `local`.
  Para los eventos sin jugador (rebotes y pérdidas de equipo) se usa `local`, que es coherente
  con el último tiro en el 99,4-100 % de los casos en las 10 temporadas.
- **Orden de los titulares.** En la 2019/20 los eventos de inicio de periodo (121, 122, 600)
  tienen un `order` anterior al de los titulares (599): el primer stint se abre en cuanto la
  pista está completa.
- **Rebotes y pérdidas de equipo** usan los mismos códigos (101, 104, 106) sin `playerLicenseId`
  y hay que contarlos: el PBP trae ~12 % más rebotes ofensivos y ~4 % más pérdidas que el
  boxscore de jugadores. Los tiros de campo y libres coinciden exactamente con el boxscore.

## Posesiones

`FGA + 0,44·FTA − OREB + TOV` por equipo, con rebotes y pérdidas de equipo incluidos. Las
posesiones de un stint son la media de los dos equipos. Control: en un partido las posesiones de
los dos equipos no pueden diferir en más de 1; con esta estimación la diferencia media es de
~1,5 (el resto es el ruido de la aproximación `0,44·FTA`). El ritmo sube de forma casi
monótona de 74,3 posesiones por equipo y partido (2016/17) a 78,1 (2025/26), según los
totales del boxscore, independientes del PBP.

Los stints con menos de 0,5 posesiones se descartan del ajuste: suponen el 1,4 % de las
posesiones y el 2,3 % de los puntos.

## Cobertura de la validación

Un partido se descarta si los minutos de algún jugador difieren más de 30 s, si el +/- de
algún jugador no coincide exactamente, si el margen final no cuadra o si hay cambios
incoherentes. Valida el 90,5 % (2.763 de 3.054): 96-100 % de la 2020/21 a la 2025/26
(excepto el 87 % de la 2024/25, con discrepancias de +/- en las jornadas 1-3) y 75-87 % de la
2016/17 a la 2019/20. Los descartes son discrepancias de las propias fuentes, no un filtro por
rendimiento.
