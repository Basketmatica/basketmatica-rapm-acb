"""RAPM ofensivo/defensivo por regresión ridge sobre stints.

Cada stint aporta dos filas, una por equipo atacante:

    y = 100 · puntos / posesiones
      ~ mu + ventaja · (±1) + Σ ataque_j(en pista) + Σ defensa_k(rival)

con peso = posesiones. El intercepto ``mu`` y la ventaja de campo no se penalizan. Con ``def``
el coeficiente es "puntos concedidos por 100 posesiones": el DRAPM se presenta con el signo
cambiado (positivo = mejor defensa). RAPM = ORAPM + DRAPM, en puntos por 100 posesiones.

Las posesiones de un stint son la media de las estimadas para los dos equipos (las posesiones
se alternan, y así se reduce el ruido de los eventos de equipo que el PBP no atribuye).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
import scipy.linalg as sla
import scipy.sparse as sp


@dataclass
class Datos:
    ids: np.ndarray  # id de jugador de cada columna
    loc: np.ndarray  # (N,5) índices de los locales
    vis: np.ndarray  # (N,5) índices de los visitantes
    pts_l: np.ndarray
    pts_v: np.ndarray
    pos: np.ndarray  # posesiones del stint
    partido: np.ndarray

    @property
    def n_jug(self) -> int:
        return len(self.ids)

    def __len__(self) -> int:
        return len(self.pos)


def posesiones(df: pd.DataFrame) -> pd.Series:
    pl = df.fga_l + 0.44 * df.fta_l - df.oreb_l + df.tov_l
    pv = df.fga_v + 0.44 * df.fta_v - df.oreb_v + df.tov_v
    return (pl + pv) / 2


def preparar(stints: pd.DataFrame, min_pos: float = 0.5) -> Datos:
    """Pasa de stints a matrices. Descarta los stints con menos de ``min_pos`` posesiones."""
    df = stints.assign(_pos=posesiones(stints))
    df = df[df._pos >= min_pos]
    loc = np.array(df.local.tolist())
    vis = np.array(df.visitante.tolist())
    ids = np.unique(np.concatenate([loc.ravel(), vis.ravel()]))
    return Datos(
        ids, np.searchsorted(ids, loc), np.searchsorted(ids, vis),
        df.pts_local.to_numpy(float), df.pts_visitante.to_numpy(float),
        df._pos.to_numpy(float), df.game_id.to_numpy(),
    )  # fmt: skip


def matriz(d: Datos, filas: np.ndarray | None = None):
    """Devuelve ``(X, y, w)``. ``filas`` selecciona stints (se usan sus dos filas)."""
    sel = np.arange(len(d)) if filas is None else filas
    n, m = d.n_jug, len(sel)
    loc, vis = d.loc[sel], d.vis[sel]
    r = np.arange(2 * m)
    # filas 0..m-1: ataca el local; m..2m-1: ataca el visitante
    off = np.vstack([loc, vis])
    dfn = np.vstack([vis, loc]) + n
    cols = np.hstack([off, dfn, np.full((2 * m, 1), 2 * n), np.full((2 * m, 1), 2 * n + 1)])
    vals = np.hstack(
        [np.ones((2 * m, 10)), np.r_[np.ones(m), -np.ones(m)][:, None], np.ones((2 * m, 1))]
    )
    rows = np.repeat(r, 12)
    X = sp.csr_matrix((vals.ravel(), (rows, cols.ravel())), shape=(2 * m, 2 * n + 2))
    pos = d.pos[sel]
    y = 100 * np.r_[d.pts_l[sel], d.pts_v[sel]] / np.r_[pos, pos]
    w = np.r_[pos, pos]
    return X, y, w


def _normales(X, y, w):
    Xw = X.T @ sp.diags(w)
    return (Xw @ X).toarray(), Xw @ y


def _resolver(A, b, lam: float, n: int) -> np.ndarray:
    pen = np.r_[np.full(2 * n, lam), 0.0, 0.0]
    return sla.solve(A + np.diag(pen), b, assume_a="pos")


def ajustar(d: Datos, lam: float, filas: np.ndarray | None = None) -> np.ndarray:
    """Coeficientes ``[ataque(n), defensa(n), ventaja, intercepto]``."""
    X, y, w = matriz(d, filas)
    A, b = _normales(X, y, w)
    return _resolver(A, b, lam, d.n_jug)


def cv_lambda(d: Datos, lambdas, k: int = 10, semilla: int = 2026) -> pd.DataFrame:
    """Validación cruzada agrupada por partido: MSE ponderado de cada lambda."""
    rng = np.random.default_rng(semilla)
    partidos = np.unique(d.partido)
    carpeta = dict(zip(partidos, rng.permutation(len(partidos)) % k, strict=True))
    fold = np.array([carpeta[p] for p in d.partido])
    err = {lam: 0.0 for lam in lambdas}
    peso = 0.0
    for f in range(k):
        tr, te = np.flatnonzero(fold != f), np.flatnonzero(fold == f)
        A, b = _normales(*matriz(d, tr))
        Xt, yt, wt = matriz(d, te)
        for lam in lambdas:
            beta = _resolver(A, b, lam, d.n_jug)
            err[lam] += float(np.sum(wt * (yt - Xt @ beta) ** 2))
        peso += float(wt.sum())
    return pd.DataFrame({"lambda": list(err), "mse": [e / peso for e in err.values()]})


def tabla(d: Datos, beta: np.ndarray) -> pd.DataFrame:
    """ORAPM, DRAPM (signo cambiado: positivo = mejor) y RAPM por jugador, y posesiones."""
    n = d.n_jug
    pos = np.zeros(n)
    for idx in (d.loc, d.vis):
        np.add.at(pos, idx.ravel(), np.repeat(d.pos, 5))
    t = pd.DataFrame(
        {"player_id": d.ids, "posesiones": pos, "orapm": beta[:n], "drapm": -beta[n : 2 * n]}
    )
    t["rapm"] = t.orapm + t.drapm
    return t
