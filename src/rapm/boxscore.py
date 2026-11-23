"""Lectura del boxscore oficial (``matchdata/Result/boxscores``) para validar los stints."""

from __future__ import annotations

import pandas as pd


def _minutos(txt) -> float:
    """``"12:24"`` -> 12,4 minutos."""
    if not txt:
        return 0.0
    m, _, s = str(txt).partition(":")
    return int(m) + (int(s) / 60 if s else 0)


def jugadores(bs: dict) -> pd.DataFrame:
    """Una fila por jugador del partido: ``player_id``, ``minutes`` y ``plus_minus``."""
    filas = []
    for equipo in bs.get("teamBoxscores", []):
        periodos = equipo.get("statsByPeriods", [])
        total = next(
            (p for p in periodos if p.get("quarter") == 0), periodos[0] if periodos else {}
        )
        for j in total.get("stats", {}).get("players", []):
            filas.append({
                "player_id": str(j["player"]["id"]), "minutes": _minutos(j.get("playTime")),
                "plus_minus": j.get("plusMinus") or 0,
            })  # fmt: skip
    return pd.DataFrame(filas, columns=["player_id", "minutes", "plus_minus"])


def lados(bs: dict, id_local: int) -> dict:
    """``player_id -> True si juega en el equipo local`` según el boxscore."""
    out = {}
    for equipo in bs.get("teamBoxscores", []):
        es_local = equipo.get("team", {}).get("id") == id_local
        periodos = equipo.get("statsByPeriods", [])
        total = next(
            (p for p in periodos if p.get("quarter") == 0), periodos[0] if periodos else {}
        )
        for j in total.get("stats", {}).get("players", []):
            out[j["player"]["id"]] = es_local
    return out


def nombres(bs: dict) -> list[dict]:
    """Una fila por jugador: id, nombre, equipo y minutos (para la tabla de jugadores)."""
    filas = []
    for equipo in bs.get("teamBoxscores", []):
        periodos = equipo.get("statsByPeriods", [])
        total = next(
            (p for p in periodos if p.get("quarter") == 0), periodos[0] if periodos else {}
        )
        for j in total.get("stats", {}).get("players", []):
            info = j["player"]
            filas.append({
                "player_id": str(info["id"]),
                "nombre": info.get("nickname") or info.get("firstInitialAndLastName") or "",
                "equipo": equipo.get("team", {}).get("fullName", ""),
                "minutos": _minutos(j.get("playTime")),
            })  # fmt: skip
    return filas
