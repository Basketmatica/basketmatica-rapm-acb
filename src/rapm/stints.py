"""Reconstrucción de stints (tramos con los mismos 10 jugadores en pista) a partir del PBP.

Un stint termina en cada cambio, en cada final de periodo y empieza cuando ambos equipos
vuelven a tener 5 en pista. Los puntos se atribuyen con la diferencia de marcador entre eventos.
Lógica adaptada de ``metrics/lineups.py`` de basketmatica-core (repo privado).
"""

from __future__ import annotations

from dataclasses import dataclass, field

import pandas as pd

from . import pbp

COLUMNAS = [
    "game_id", "periodo", "inicio", "fin", "local", "visitante", "pts_local", "pts_visitante",
    "fga_l", "fta_l", "oreb_l", "tov_l", "fga_v", "fta_v", "oreb_v", "tov_v",
]  # fmt: skip


@dataclass
class _Stint:
    periodo: int
    inicio: int
    local: tuple
    visitante: tuple
    pts_l: int = 0
    pts_v: int = 0
    cuenta: dict = field(default_factory=lambda: dict.fromkeys(
        ("fga_l", "fta_l", "oreb_l", "tov_l", "fga_v", "fta_v", "oreb_v", "tov_v"), 0
    ))  # fmt: skip


def _cerrar(s: _Stint, fin: int, game_id) -> dict:
    return {
        "game_id": game_id, "periodo": s.periodo, "inicio": s.inicio, "fin": fin,
        "local": s.local, "visitante": s.visitante, "pts_local": s.pts_l,
        "pts_visitante": s.pts_v, **s.cuenta,
    }  # fmt: skip


def reconstruir_partido(
    plays: list[dict], game_id, lados: dict | None = None
) -> tuple[pd.DataFrame, dict]:
    """Stints de un partido y diagnóstico.

    Devuelve ``(stints, diag)``. ``diag`` cuenta anomalías: ``sale_sin_estar``,
    ``entra_ya_en_pista`` y ``puntos_en_cambio`` (puntos anotados mientras algún equipo no tenía
    5 en pista; se asignan al stint anterior).

    ``lados`` (``player_id -> es_local``, del boxscore) manda sobre el campo ``local`` de cada
    evento con jugador: en la 2019/20 los diez titulares vienen marcados como locales.
    """
    plays = pbp.ordenar(plays)
    pista = {True: set(), False: set()}
    diag = {"sale_sin_estar": 0, "entra_ya_en_pista": 0, "puntos_en_cambio": 0}
    stints: list[dict] = []
    s: _Stint | None = None
    periodo = None
    marc_l = marc_v = 0
    t_fin_periodo = 0

    def abrir(t: int) -> None:
        nonlocal s
        if len(pista[True]) == 5 and len(pista[False]) == 5:
            s = _Stint(periodo, t, tuple(sorted(pista[True])), tuple(sorted(pista[False])))

    def cerrar(t: int) -> None:
        nonlocal s
        if s is not None:
            fila = _cerrar(s, t, game_id)
            hay_algo = fila["fin"] > fila["inicio"] or fila["pts_local"] or fila["pts_visitante"]
            if hay_algo:
                stints.append(fila)
            s = None

    def lado_de(p: dict) -> bool:
        pid = p["playerLicenseId"]
        if lados is not None and pid in lados:
            return lados[pid]
        return p["local"]

    for p in plays:
        tipo = p["playType"]
        if tipo == pbp.TITULAR:
            pista[lado_de(p)].add(p["playerLicenseId"])
            if periodo is not None and s is None:
                # algunos partidos (2019/20) emiten eventos de inicio de periodo ANTES de los
                # titulares: el stint inicial se abre en cuanto la pista está completa
                abrir(pbp.inicio_periodo(periodo))
            continue
        t = pbp.segundos_juego(p)
        if p["quarter"] != periodo:
            cerrar(t_fin_periodo)
            periodo = p["quarter"]
            t_fin_periodo = pbp.inicio_periodo(periodo) + pbp.duracion_periodo(periodo)
            abrir(pbp.inicio_periodo(periodo))
        pid, lado = p["playerLicenseId"], lado_de(p)
        if tipo in (pbp.ENTRA, pbp.SALE):
            cerrar(t)
            if tipo == pbp.SALE:
                if pid not in pista[lado]:
                    diag["sale_sin_estar"] += 1
                pista[lado].discard(pid)
            else:
                if pid in pista[lado]:
                    diag["entra_ya_en_pista"] += 1
                pista[lado].add(pid)
            abrir(t)
            continue
        dl, dv = p["scoreHome"] - marc_l, p["scoreAway"] - marc_v
        if dl or dv:
            marc_l, marc_v = p["scoreHome"], p["scoreAway"]
            if s is not None:
                s.pts_l += dl
                s.pts_v += dv
            elif stints and stints[-1]["periodo"] == periodo:
                stints[-1]["pts_local"] += dl
                stints[-1]["pts_visitante"] += dv
                diag["puntos_en_cambio"] += 1
            else:
                diag["puntos_en_cambio"] += 1
        if s is not None:
            suf = "l" if lado else "v"
            if tipo in pbp.TIROS_CAMPO:
                s.cuenta[f"fga_{suf}"] += 1
            elif tipo in pbp.TIROS_LIBRES:
                s.cuenta[f"fta_{suf}"] += 1
            elif tipo == pbp.REB_OFENSIVO:  # incluye los rebotes de equipo (sin jugador)
                s.cuenta[f"oreb_{suf}"] += 1
            elif tipo == pbp.PERDIDA:
                s.cuenta[f"tov_{suf}"] += 1
    cerrar(t_fin_periodo)
    df = pd.DataFrame(stints, columns=COLUMNAS)
    return df, diag


def minutos_y_pm(stints: pd.DataFrame) -> pd.DataFrame:
    """Segundos en pista y +/- por jugador, sumando sus stints."""
    filas: dict = {}
    for r in stints.itertuples(index=False):
        dur = r.fin - r.inicio
        for pid in r.local:
            f = filas.setdefault(pid, [0, 0])
            f[0] += dur
            f[1] += r.pts_local - r.pts_visitante
        for pid in r.visitante:
            f = filas.setdefault(pid, [0, 0])
            f[0] += dur
            f[1] += r.pts_visitante - r.pts_local
    return pd.DataFrame.from_dict(filas, orient="index", columns=["segundos", "pm"])


def validar_contra_boxscore(stints: pd.DataFrame, box: pd.DataFrame, tol_seg: float = 30) -> dict:
    """Compara minutos (±``tol_seg``) y +/- (exacto) con el boxscore oficial.

    ``box`` lleva ``player_id``, ``minutes`` y ``plus_minus``. Un partido valida si todos los
    jugadores con minutos coinciden.
    """
    rec = minutos_y_pm(stints)
    box = box.assign(player_id=box["player_id"].astype(str)).set_index("player_id")
    rec.index = rec.index.astype(str)
    jugadores = box.index.union(rec.index)
    n_min = n_pm = 0
    for pid in jugadores:
        seg_box = round(box["minutes"].get(pid, 0) * 60)
        pm_box = box["plus_minus"].get(pid, 0)
        seg_rec = rec["segundos"].get(pid, 0)
        pm_rec = rec["pm"].get(pid, 0)
        n_min += abs(seg_rec - seg_box) > tol_seg
        n_pm += pm_rec != pm_box
    return {"jugadores": len(jugadores), "minutos_mal": int(n_min), "pm_mal": int(n_pm),
            "valido": n_min == 0 and n_pm == 0}  # fmt: skip
