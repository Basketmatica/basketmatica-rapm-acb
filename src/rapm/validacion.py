"""Validación fuera de muestra: ¿qué valoración de jugador predice mejor el margen futuro?

Cada valoración se estima con las temporadas ANTERIORES y se evalúa en los stints de la
temporada siguiente. La predicción de un stint es ``Σ valoración(5 locales) − Σ valoración(5
visitantes)``, con 0 para los jugadores sin historial. La métrica es el r² ponderado por
posesiones entre el margen predicho y el real (por 100 posesiones): no depende de la escala, así
que el +/- bruto, el on/off y el RAPM compiten en igualdad.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from . import LAMBDAS, SEMILLA, modelo

MIN_POS = 0.5


def _con_pos(stints: pd.DataFrame) -> pd.DataFrame:
    df = stints.assign(pos=modelo.posesiones(stints))
    df = df[df.pos >= MIN_POS].copy()
    df["margen"] = df.pts_local - df.pts_visitante
    return df


def _largo(df: pd.DataFrame) -> pd.DataFrame:
    """Una fila por (jugador, stint) con el margen y las posesiones desde su equipo."""
    partes = []
    for lado, col, signo in (("L", "local", 1), ("V", "visitante", -1)):
        ids = np.array(df[col].tolist())
        clave = df.game_id.astype(str).to_numpy() + lado
        partes.append(
            pd.DataFrame(
                {
                    "player_id": ids.ravel(),
                    "clave": np.repeat(clave, 5),
                    "margen": np.repeat(signo * df.margen.to_numpy(), 5),
                    "pos": np.repeat(df.pos.to_numpy(), 5),
                }
            )
        )
    return pd.concat(partes, ignore_index=True)


def valoracion_pm_bruto(stints: pd.DataFrame) -> pd.Series:
    """+/- por 100 posesiones con el jugador en pista."""
    g = _largo(_con_pos(stints)).groupby("player_id")[["margen", "pos"]].sum()
    return 100 * g.margen / g.pos


def valoracion_on_off(stints: pd.DataFrame) -> pd.Series:
    """Net rating del equipo con el jugador en pista menos sin él (por 100 posesiones).

    El "sin él" se calcula solo en los partidos en que jugó.
    """
    largo = _largo(_con_pos(stints))
    on = largo.groupby(["player_id", "clave"])[["margen", "pos"]].sum()
    # ``largo`` repite cada stint 5 veces (una por jugador): el total del equipo se divide por 5
    por_clave = largo.groupby("clave")
    total_m = por_clave.margen.sum() / 5
    total_p = por_clave.pos.sum() / 5
    on = on.reset_index()
    on["off_m"] = on.clave.map(total_m) - on.margen
    on["off_p"] = on.clave.map(total_p) - on.pos
    g = on.groupby("player_id")[["margen", "pos", "off_m", "off_p"]].sum()
    ok = g.off_p > 0
    return (100 * g.margen / g.pos - 100 * g.off_m / g.off_p.where(ok)).fillna(0)


def valoracion_rapm(stints: pd.DataFrame, lam: float) -> pd.Series:
    d = modelo.preparar(stints)
    return modelo.tabla(d, modelo.ajustar(d, lam)).set_index("player_id").rapm


def elegir_lambda(stints: pd.DataFrame, k: int = 5) -> float:
    cv = modelo.cv_lambda(modelo.preparar(stints), LAMBDAS, k=k, semilla=SEMILLA)
    return float(cv.loc[cv.mse.idxmin(), "lambda"])


def predecir(val: pd.Series, stints: pd.DataFrame) -> np.ndarray:
    loc = np.array(stints.local.tolist())
    vis = np.array(stints.visitante.tolist())
    v = val.to_dict()
    f = np.vectorize(lambda x: v.get(x, 0.0))
    return f(loc).sum(axis=1) - f(vis).sum(axis=1)


def r2_ponderado(pred: np.ndarray, real: np.ndarray, w: np.ndarray) -> float:
    mp, mr = np.average(pred, weights=w), np.average(real, weights=w)
    cov = np.average((pred - mp) * (real - mr), weights=w)
    vp, vr = np.average((pred - mp) ** 2, weights=w), np.average((real - mr) ** 2, weights=w)
    return float(cov**2 / (vp * vr))


def predicciones(entrena: pd.DataFrame, prueba: pd.DataFrame, lam: float | None = None) -> dict:
    """Predicciones de cada valoración, estimada en ``entrena``, sobre los stints de ``prueba``.

    ``apm`` es el mismo modelo con lambda = 1 (prácticamente sin regularizar).
    """
    lam = elegir_lambda(entrena) if lam is None else lam
    p = _con_pos(prueba)
    rapm = valoracion_rapm(entrena, lam)
    vals = {
        "rapm": rapm,
        "apm": valoracion_rapm(entrena, 1.0),
        "pm_bruto": valoracion_pm_bruto(entrena),
        "on_off": valoracion_on_off(entrena),
    }
    conocidos = set(rapm.index)
    con_nuevos = [
        not (set(a) | set(b)) <= conocidos for a, b in zip(p.local, p.visitante, strict=True)
    ]
    return {
        "lambda": lam,
        "partido": p.game_id.to_numpy(),
        "w": p.pos.to_numpy(),
        "real": 100 * p.margen.to_numpy() / p.pos.to_numpy(),
        "pred": {n: predecir(v, p) for n, v in vals.items()},
        "con_nuevos": np.array(con_nuevos),
    }


def evaluar(entrena: pd.DataFrame, prueba: pd.DataFrame, lam: float | None = None) -> dict:
    """r² fuera de muestra de cada valoración, estimada en ``entrena`` y evaluada en ``prueba``."""
    r = predicciones(entrena, prueba, lam)
    out = {"lambda": r["lambda"], "stints_prueba": len(r["w"])}
    for nombre, pred in r["pred"].items():
        out[f"r2_{nombre}"] = r2_ponderado(pred, r["real"], r["w"])
    out["stints_con_jugador_nuevo_%"] = float(100 * r["con_nuevos"].mean())
    return out


def bootstrap_r2(preds: list[dict], n: int = 1000, semilla: int = SEMILLA) -> pd.DataFrame:
    """IC90% (bootstrap por partido) del r² de cada valoración y de sus diferencias con el RAPM.

    ``preds`` son resultados de ``predicciones`` (p. ej. una por temporada de prueba); se juntan.
    """
    partido = np.concatenate([p["partido"] + 10**7 * i for i, p in enumerate(preds)])
    w = np.concatenate([p["w"] for p in preds])
    real = np.concatenate([p["real"] for p in preds])
    pred = {k: np.concatenate([p["pred"][k] for p in preds]) for k in preds[0]["pred"]}
    juegos, idx = np.unique(partido, return_inverse=True)
    rng = np.random.default_rng(semilla)
    res = {k: [] for k in pred}
    for _ in range(n):
        mult = np.bincount(rng.integers(0, len(juegos), len(juegos)), minlength=len(juegos))[idx]
        ww = w * mult
        for k, v in pred.items():
            res[k].append(r2_ponderado(v, real, ww))
    r2 = {k: r2_ponderado(v, real, w) for k, v in pred.items()}
    filas = []
    for k in pred:
        r = np.array(res[k])
        fila = {
            "valoracion": k,
            "r2": r2[k],
            "ic90_bajo": np.quantile(r, 0.05),
            "ic90_alto": np.quantile(r, 0.95),
        }
        if k != "rapm":
            d = np.array(res["rapm"]) - r
            fila["rapm_menos_este"] = r2["rapm"] - r2[k]
            fila["dif_ic90_bajo"] = np.quantile(d, 0.05)
            fila["dif_ic90_alto"] = np.quantile(d, 0.95)
            fila["p_rapm_mejor"] = float((d > 0).mean())
        filas.append(fila)
    return pd.DataFrame(filas)
