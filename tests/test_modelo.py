import numpy as np
import pandas as pd
from scipy.stats import spearmanr

from rapm import modelo


def _liga_sintetica(n_stints=12000, semilla=1):
    """8 equipos x 10 jugadores con efectos conocidos; stints con quintetos aleatorios."""
    rng = np.random.default_rng(semilla)
    n_eq, por_eq = 8, 10
    jug = np.arange(n_eq * por_eq)
    of = rng.normal(0, 2.0, len(jug))
    de = rng.normal(0, 2.0, len(jug))  # + = concede menos
    filas = []
    for g in range(n_stints):
        a, b = rng.choice(n_eq, 2, replace=False)
        loc = rng.choice(jug[a * por_eq : (a + 1) * por_eq], 5, replace=False)
        vis = rng.choice(jug[b * por_eq : (b + 1) * por_eq], 5, replace=False)
        pos = rng.integers(3, 14)
        mu_l = 110 + 2.5 + of[loc].sum() - de[vis].sum()
        mu_v = 110 - 2.5 + of[vis].sum() - de[loc].sum()
        pl = max(0, round(rng.normal(mu_l * pos / 100, 1.05 * np.sqrt(pos))))
        pv = max(0, round(rng.normal(mu_v * pos / 100, 1.05 * np.sqrt(pos))))
        filas.append({
            "game_id": g // 10, "local": tuple(sorted(loc)), "visitante": tuple(sorted(vis)),
            "pts_local": pl, "pts_visitante": pv, "fga_l": pos, "fta_l": 0, "oreb_l": 0,
            "tov_l": 0, "fga_v": pos, "fta_v": 0, "oreb_v": 0, "tov_v": 0,
        })  # fmt: skip
    return pd.DataFrame(filas), of, de


def test_ridge_recupera_el_orden_y_el_intercepto():
    df, of, de = _liga_sintetica()
    d = modelo.preparar(df)
    beta = modelo.ajustar(d, lam=300)
    n = d.n_jug
    assert abs(beta[2 * n + 1] - 110) < 1.5  # intercepto = puntos por 100 posesiones medios
    assert 1.0 < beta[2 * n] < 4.0  # ventaja de campo (real: 2,5)
    t = modelo.tabla(d, beta)
    verdadero = (of + de)[t.player_id.to_numpy()]  # de>0: concede menos
    # Con este ruido (≈0,79 observado) el umbral detecta errores de signo o estructura.
    assert spearmanr(t.rapm, verdadero).statistic > 0.7
    assert spearmanr(t.orapm, of[t.player_id.to_numpy()]).statistic > 0.7
    assert spearmanr(t.drapm, de[t.player_id.to_numpy()]).statistic > 0.7


def test_cv_prefiere_regularizar_de_forma_moderada():
    df, _, _ = _liga_sintetica()
    d = modelo.preparar(df)
    cv = modelo.cv_lambda(d, [10, 3000, 1_000_000], k=5).set_index("lambda").mse
    assert cv[3000] < cv[10]  # casi sin regularizar: sobreajusta
    assert cv[3000] < cv[1_000_000]  # regularizar de más: infraajusta
