"""Regenera todas las tablas y cifras: RAPM de la ventana principal, intervalos y validación.

Uso: ``uv run python scripts/analisis.py [--rapido]``. ``--rapido`` reduce el bootstrap a 100
réplicas y la validación cruzada a 3 pliegues (solo para depurar).
"""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import pandas as pd

from rapm import (
    LAMBDAS,
    MIN_POS_RANKING,
    N_BOOT,
    SEMILLA,
    TEMPORADAS,
    VENTANA_PRINCIPAL,
    graficos,
    incertidumbre,
    modelo,
    validacion,
)  # fmt: skip

RAIZ = Path(__file__).resolve().parents[1]
STINTS, TABLAS = RAIZ / "data" / "stints", RAIZ / "outputs" / "tablas"
FIGURAS = RAIZ / "outputs" / "figuras"


def cargar(temporadas) -> dict[str, pd.DataFrame]:
    out = {}
    for t in temporadas:
        d = pd.read_parquet(STINTS / f"acb_stints_{t}.parquet")
        d["local"] = d.local.apply(tuple)
        d["visitante"] = d.visitante.apply(tuple)
        d["game_id"] = d.game_id.astype(int)
        out[t] = d
    return out


def jugadores(temporadas) -> pd.DataFrame:
    """Nombre y equipo más reciente de cada jugador (``player_id`` como entero)."""
    j = pd.concat([pd.read_csv(STINTS / f"jugadores_{t}.csv").assign(temp=t) for t in temporadas])
    j = j.sort_values(["temp", "minutos"]).drop_duplicates("player_id", keep="last")
    return j.assign(player_id=j.player_id.astype(int))[["player_id", "nombre", "equipo"]]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--rapido", action="store_true")
    a = ap.parse_args()
    n_boot, k_cv = (100, 3) if a.rapido else (N_BOOT, 10)
    t0 = time.time()
    TABLAS.mkdir(parents=True, exist_ok=True)
    FIGURAS.mkdir(parents=True, exist_ok=True)
    T = cargar(TEMPORADAS)
    res: dict = {
        "semilla": SEMILLA,
        "ventana": list(VENTANA_PRINCIPAL),
        "min_pos_ranking": MIN_POS_RANKING,
    }

    # Cobertura: partidos que validan contra el boxscore, por temporada
    cob = []
    for t in TEMPORADAS:
        v = pd.read_csv(STINTS / f"validacion_{t}.csv")
        cob.append({"temporada": t, "partidos": len(v), "validos": int(v.valido.sum())})
    cob = pd.DataFrame(cob).assign(pct=lambda x: (100 * x.validos / x.partidos).round(1))
    cob.to_csv(TABLAS / "cobertura.csv", index=False)
    res["cobertura"] = cob.set_index("temporada").to_dict("index")

    # Modelo principal: ventana de 3 temporadas
    s = pd.concat([T[t] for t in VENTANA_PRINCIPAL], ignore_index=True)
    d = modelo.preparar(s)
    cv = modelo.cv_lambda(d, LAMBDAS, k=k_cv, semilla=SEMILLA)
    cv.to_csv(TABLAS / "cv_lambda.csv", index=False)
    lam = float(cv.loc[cv.mse.idxmin(), "lambda"])
    beta = modelo.ajustar(d, lam)
    n = d.n_jug
    res["modelo"] = {
        "lambda": lam, "ventaja_local": float(beta[2 * n]), "intercepto": float(beta[2 * n + 1]),
        "stints": len(d), "partidos": int(len(set(d.partido))), "jugadores": n,
    }  # fmt: skip
    t = modelo.tabla(d, beta)
    boot = incertidumbre.bootstrap_jugadores(d, lam, n=n_boot)
    t = t.merge(incertidumbre.resumen(d, boot), on="player_id")
    t["pm_bruto"] = t.player_id.map(validacion.valoracion_pm_bruto(s))
    t["on_off"] = t.player_id.map(validacion.valoracion_on_off(s))
    t = t.merge(jugadores(VENTANA_PRINCIPAL), on="player_id", how="left")
    rk = (
        t[t.posesiones >= MIN_POS_RANKING]
        .sort_values("rapm", ascending=False)
        .reset_index(drop=True)
    )
    rk.insert(0, "rango", rk.index + 1)
    rk.round(3).to_csv(TABLAS / "rapm_ventana_2023_2026.csv", index=False)
    res["ranking"] = {
        "jugadores": len(rk), "sd_rapm": float(rk.rapm.std()),
        "anchura_media_ic90": float((rk.rapm_ic_alto - rk.rapm_ic_bajo).mean()),
        "corr_rapm_pm_bruto": float(rk.rapm.corr(rk.pm_bruto)),
        "corr_rapm_on_off": float(rk.rapm.corr(rk.on_off)),
    }  # fmt: skip

    # RAPM de cada temporada por separado (lambda por validación cruzada de la propia temporada)
    por_t = []
    for tt in TEMPORADAS:
        dt = modelo.preparar(T[tt])
        lt = float(
            modelo.cv_lambda(dt, LAMBDAS, k=k_cv).pipe(lambda c: c.loc[c.mse.idxmin(), "lambda"])
        )
        tab = modelo.tabla(dt, modelo.ajustar(dt, lt))
        por_t.append(tab[tab.posesiones >= 1000].assign(temporada=tt, lambda_=lt))
    pd.concat(por_t).round(3).to_csv(TABLAS / "rapm_por_temporada.csv", index=False)

    # Validación fuera de muestra: 3 temporadas previas -> temporada siguiente
    preds, filas = [], []
    for i, tt in enumerate(TEMPORADAS):
        if i < 3:
            continue
        ent = pd.concat([T[x] for x in TEMPORADAS[i - 3 : i]], ignore_index=True)
        p = validacion.predicciones(ent, T[tt])
        preds.append(p)
        r2 = {
            f"r2_{k}": validacion.r2_ponderado(v, p["real"], p["w"]) for k, v in p["pred"].items()
        }
        filas.append({"prueba": tt, "lambda": p["lambda"], **r2})
    pd.DataFrame(filas).round(5).to_csv(TABLAS / "validacion_por_temporada.csv", index=False)
    vb = validacion.bootstrap_r2(preds, n=200 if a.rapido else 1000)
    vb.round(5).to_csv(TABLAS / "validacion_bootstrap.csv", index=False)
    vbi = vb.set_index("valoracion")
    nuevos = pd.Series([x for p in preds for x in p["con_nuevos"]])
    res["validacion"] = {
        "temporadas_prueba": [f["prueba"] for f in filas],
        "partidos_prueba": int(sum(len(set(p["partido"])) for p in preds)),
        "r2": vbi.r2.to_dict(),
        "rapm_menos_pm_bruto": vbi.loc[
            "pm_bruto", ["rapm_menos_este", "dif_ic90_bajo", "dif_ic90_alto"]
        ].to_dict(),
        "stints_con_jugador_nuevo_%": float(100 * nuevos.mean()),
    }

    figs = {
        "fig1_validacion": graficos.fig_validacion(
            vb, res["validacion"]["partidos_prueba"], len(filas)
        ),
        "fig2_temporadas": graficos.fig_temporadas(pd.DataFrame(filas)),
        "fig3_ranking": graficos.fig_ranking(rk),
        "fig4_pm_vs_rapm": graficos.fig_pm_vs_rapm(rk),
        "fig5_ataque_defensa": graficos.fig_ataque_defensa(rk),
    }
    for nombre, fig in figs.items():
        fig.savefig(FIGURAS / f"{nombre}.png")

    (RAIZ / "outputs" / "resultados.json").write_text(
        json.dumps(res, ensure_ascii=False, indent=2, default=float), encoding="utf-8"
    )
    print(f"listo en {time.time() - t0:.0f} s; λ={lam:g}; {len(rk)} jugadores en el ranking")


if __name__ == "__main__":
    main()
