from rapm import pbp
from rapm.stints import minutos_y_pm, reconstruir_partido

L = [1, 2, 3, 4, 5]
V = [11, 12, 13, 14, 15]


class Partido:
    """Constructor de PBP sintético: el reloj se da en segundos de juego transcurridos."""

    def __init__(self):
        self.plays, self.n, self.sl, self.sv = [], 0, 0, 0
        for pid in L:
            self.ev(pbp.TITULAR, 1, 0, pid, True)
        for pid in V:
            self.ev(pbp.TITULAR, 1, 0, pid, False)

    def ev(self, tipo, periodo, t, pid, local, pts=0):
        if local:
            self.sl += pts
        else:
            self.sv += pts
        resto = pbp.duracion_periodo(periodo) - (t - pbp.inicio_periodo(periodo))
        self.n += 10
        self.plays.append({
            "order": self.n, "playType": tipo, "quarter": periodo, "minute": resto // 60,
            "second": resto % 60, "local": local, "scoreHome": self.sl, "scoreAway": self.sv,
            "playerLicenseId": pid,
        })  # fmt: skip

    def cambio(self, periodo, t, sale, entra, local):
        self.ev(pbp.SALE, periodo, t, sale, local)
        self.ev(pbp.ENTRA, periodo, t, entra, local)


def test_un_cambio_parte_el_stint_y_reparte_puntos():
    g = Partido()
    g.ev(pbp.DOS_ANOTADO[0], 1, 100, 1, True, pts=2)
    g.cambio(1, 200, sale=5, entra=6, local=True)
    g.ev(pbp.TRIPLE_ANOTADO[0], 1, 300, 11, False, pts=3)
    df, diag = reconstruir_partido(g.plays, "g1")
    assert sum(diag.values()) == 0
    assert len(df) == 2  # [0,200) y [200,600): el periodo termina en 600
    assert list(df.pts_local) == [2, 0] and list(df.pts_visitante) == [0, 3]
    assert list(df.fin - df.inicio) == [200, 400]
    assert 6 in df.local.iloc[1] and 5 not in df.local.iloc[1]


def test_rafaga_de_cambios_no_crea_stints_de_duracion_cero():
    g = Partido()
    g.ev(pbp.SALE, 1, 200, 4, True)
    g.ev(pbp.SALE, 1, 200, 5, True)
    g.ev(pbp.ENTRA, 1, 200, 6, True)
    g.ev(pbp.ENTRA, 1, 200, 7, True)
    df, _ = reconstruir_partido(g.plays, "g1")
    assert (df.fin - df.inicio).min() > 0
    assert len(df) == 2


def test_el_quinteto_pasa_de_un_periodo_a_otro_y_los_stints_se_parten():
    g = Partido()
    g.ev(pbp.DOS_FALLADO[0], 1, 100, 1, True)
    g.ev(pbp.DOS_ANOTADO[0], 2, 700, 2, True, pts=2)
    df, _ = reconstruir_partido(g.plays, "g1")
    assert sorted(df.periodo.unique()) == [1, 2]
    assert (df.fin - df.inicio).sum() == 1200
    assert df[df.periodo == 2].pts_local.sum() == 2


def test_suma_de_margenes_y_pm_de_jugadores_cuadran():
    g = Partido()
    g.ev(pbp.DOS_ANOTADO[0], 1, 50, 1, True, pts=2)
    g.cambio(1, 100, sale=2, entra=8, local=True)
    g.ev(pbp.TRIPLE_ANOTADO[0], 1, 150, 8, True, pts=3)
    g.ev(pbp.DOS_ANOTADO[0], 1, 400, 12, False, pts=2)
    df, _ = reconstruir_partido(g.plays, "g1")
    assert (df.pts_local - df.pts_visitante).sum() == g.sl - g.sv == 3
    pm = minutos_y_pm(df)
    assert pm.loc[1, "pm"] == 3 and pm.loc[2, "pm"] == 2 and pm.loc[8, "pm"] == 1
    assert pm.loc[12, "pm"] == -3
    assert pm.loc[1, "segundos"] == 600 and pm.loc[2, "segundos"] == 100


def test_conteo_de_posesiones_por_equipo_en_el_stint():
    g = Partido()
    g.ev(pbp.DOS_FALLADO[0], 1, 10, 1, True)
    g.ev(pbp.REB_OFENSIVO, 1, 12, 2, True)
    g.ev(pbp.TL_ANOTADO, 1, 14, 2, True, pts=1)
    g.ev(pbp.PERDIDA, 1, 30, 11, False)
    df, _ = reconstruir_partido(g.plays, "g1")
    r = df.iloc[0]
    assert (r.fga_l, r.oreb_l, r.fta_l, r.tov_v) == (1, 1, 1, 1)


def test_titulares_posteriores_a_un_evento_de_inicio_de_periodo():
    """En la 2019/20 los eventos 121/122/600 llevan un ``order`` anterior al de los titulares."""
    g = Partido()
    inicio = {"order": 1, "playType": 600, "quarter": 1, "minute": 10, "second": 0, "local": True,
              "scoreHome": 0, "scoreAway": 0, "playerLicenseId": None}  # fmt: skip
    g.plays.insert(0, inicio)
    g.ev(pbp.DOS_ANOTADO[0], 1, 100, 1, True, pts=2)
    df, diag = reconstruir_partido(g.plays, "g1")
    assert df.inicio.min() == 0 and (df.fin - df.inicio).sum() == 600
    assert df.pts_local.sum() == 2 and diag["puntos_en_cambio"] == 0


def test_el_rebote_ofensivo_de_equipo_sin_jugador_cuenta():
    g = Partido()
    g.ev(pbp.DOS_FALLADO[0], 1, 10, 1, True)
    g.ev(pbp.REB_OFENSIVO, 1, 12, None, True)  # rebote de equipo: el PBP no trae jugador
    df, _ = reconstruir_partido(g.plays, "g1")
    assert df.iloc[0].oreb_l == 1
