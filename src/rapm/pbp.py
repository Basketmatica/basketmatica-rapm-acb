"""Lectura del jugada a jugada de api2.acb.com (``matchdata/PlayByPlay/play-by-play``).

Los códigos ``playType`` no están documentados: se dedujeron contrastando cada evento con el
cambio que provoca en ``playerStats`` (ver docs/metodo.md). Los eventos se ordenan por ``order``
(secuencia monótona); ``minute``/``second`` son el tiempo RESTANTE del periodo.
"""

from __future__ import annotations

TITULAR, ENTRA, SALE = 599, 112, 115
TL_ANOTADO, TL_FALLADO = 92, 96
DOS_ANOTADO = (93, 100)
TRIPLE_ANOTADO = (94,)
DOS_FALLADO = (97, 533)
TRIPLE_FALLADO = (98,)
REB_OFENSIVO, REB_DEFENSIVO = 101, 104
PERDIDA = 106

TIROS_CAMPO = (*DOS_ANOTADO, *TRIPLE_ANOTADO, *DOS_FALLADO, *TRIPLE_FALLADO)
TIROS_LIBRES = (TL_ANOTADO, TL_FALLADO)

DURACION_PERIODO = 600  # segundos (los 4 cuartos)
DURACION_PRORROGA = 300


def inicio_periodo(periodo: int) -> int:
    """Segundos de juego transcurridos al comenzar ``periodo`` (1-4 cuartos, 5+ prórrogas)."""
    if periodo <= 4:
        return (periodo - 1) * DURACION_PERIODO
    return 4 * DURACION_PERIODO + (periodo - 5) * DURACION_PRORROGA


def duracion_periodo(periodo: int) -> int:
    return DURACION_PERIODO if periodo <= 4 else DURACION_PRORROGA


def segundos_juego(p: dict) -> int:
    """Segundos de juego transcurridos en el momento del evento ``p``."""
    restante = p["minute"] * 60 + p["second"]
    return inicio_periodo(p["quarter"]) + duracion_periodo(p["quarter"]) - restante


def ordenar(plays: list[dict]) -> list[dict]:
    return sorted(plays, key=lambda p: p["order"])
