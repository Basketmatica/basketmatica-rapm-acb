"""Intervalos por remuestreo de partidos (bootstrap) para el RAPM de cada jugador.

Se remuestrean partidos completos con reemplazo, se reajusta con el mismo lambda y se guardan
los coeficientes. Es un intervalo de remuestreo, no de credibilidad bayesiana: el ridge está
sesgado hacia 0 y el intervalo no corrige ese sesgo.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from . import N_BOOT, SEMILLA, modelo


def bootstrap_jugadores(
    d: modelo.Datos, lam: float, n: int = N_BOOT, semilla: int = SEMILLA
) -> dict[str, np.ndarray]:
    """Devuelve ``orapm``, ``drapm`` y ``rapm`` con forma ``(n, jugadores)``."""
    X, y, w = modelo.matriz(d)
    juegos, idx = np.unique(d.partido, return_inverse=True)
    rng = np.random.default_rng(semilla)
    nj = d.n_jug
    out = {k: np.empty((n, nj)) for k in ("orapm", "drapm", "rapm")}
    for i in range(n):
        mult = np.bincount(rng.integers(0, len(juegos), len(juegos)), minlength=len(juegos))[idx]
        A, b = modelo._normales(X, y, w * np.r_[mult, mult])
        beta = modelo._resolver(A, b, lam, nj)
        out["orapm"][i], out["drapm"][i] = beta[:nj], -beta[nj : 2 * nj]
        out["rapm"][i] = out["orapm"][i] + out["drapm"][i]
    return out


def resumen(d: modelo.Datos, boot: dict[str, np.ndarray], nivel: float = 0.90) -> pd.DataFrame:
    """IC por jugador (percentiles del bootstrap) para ORAPM, DRAPM y RAPM."""
    lo, hi = (1 - nivel) / 2, 1 - (1 - nivel) / 2
    t = pd.DataFrame({"player_id": d.ids})
    for k, v in boot.items():
        t[f"{k}_ic_bajo"] = np.quantile(v, lo, axis=0)
        t[f"{k}_ic_alto"] = np.quantile(v, hi, axis=0)
    return t
