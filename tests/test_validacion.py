import numpy as np
import pandas as pd

from rapm import validacion


def _stints():
    """Equipo A (1..5) y B (11..15); el jugador 1 solo juega en los 2 primeros stints."""
    base = {"fga_l": 10, "fta_l": 0, "oreb_l": 0, "tov_l": 0,
            "fga_v": 10, "fta_v": 0, "oreb_v": 0, "tov_v": 0}  # fmt: skip
    A, B = (1, 2, 3, 4, 5), (11, 12, 13, 14, 15)
    A2 = (6, 2, 3, 4, 5)
    return pd.DataFrame([
        {**base, "game_id": 1, "local": A, "visitante": B, "pts_local": 12, "pts_visitante": 8},
        {**base, "game_id": 1, "local": A, "visitante": B, "pts_local": 12, "pts_visitante": 8},
        {**base, "game_id": 1, "local": A2, "visitante": B, "pts_local": 6, "pts_visitante": 14},
    ])  # fmt: skip


def test_pm_bruto_y_on_off_con_numeros_a_mano():
    s = _stints()
    # jugador 1: en pista en 2 stints de 10 posesiones, +4 +4 -> +8 en 20 posesiones = +40 por 100
    assert abs(validacion.valoracion_pm_bruto(s)[1] - 40) < 1e-9
    # el jugador 2 está siempre: +4 +4 -8 = 0 por 100
    assert abs(validacion.valoracion_pm_bruto(s)[2] - 0) < 1e-9
    # on/off del 1: on = +40 por 100; off (stint 3): -8 en 10 posesiones = -80 por 100 -> 120
    assert abs(validacion.valoracion_on_off(s)[1] - 120) < 1e-9
    # el jugador 2 nunca está fuera: sin "off" se queda en 0 (no se inventa un valor)
    assert validacion.valoracion_on_off(s)[2] == 0


def test_r2_ponderado_perfecto_y_nulo():
    x = np.array([1.0, 2.0, 3.0, 4.0])
    w = np.ones(4)
    assert abs(validacion.r2_ponderado(2 * x + 1, x, w) - 1) < 1e-12
    assert (
        validacion.r2_ponderado(
            np.array([1.0, -1.0, 1.0, -1.0]), np.array([1.0, 1.0, -1.0, -1.0]), w
        )
        < 1e-12
    )


def test_predecir_usa_cero_para_jugadores_sin_historial():
    s = _stints()
    val = pd.Series({1: 3.0, 2: 1.0})  # el resto no tiene valoración
    p = validacion.predecir(val, s)
    assert list(p) == [4.0, 4.0, 1.0]  # (1+3) ; (1+3) ; solo el 2 de A2, el 6 no tiene historial
