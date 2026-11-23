"""Figuras del artículo (paleta Basketmática: tinta, papel y teja).

Forma por trabajo (guía dataviz): énfasis (RAPM en el acento, el resto en gris) para comparar
valoraciones, *dumbbell* para el antes/después por temporada y un único acento para marcar los
jugadores cuyo intervalo excluye el cero. Nunca verde/rojo. El acento tiene 3,3:1 de contraste
sobre el papel (el teja de la pitagórica, 2,9:1, solo se usa en texto: ACENTO_TXT).
"""

from __future__ import annotations

import matplotlib as mpl
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.figure import Figure
from matplotlib.text import Text
from matplotlib.ticker import FuncFormatter
from matplotlib.transforms import Bbox

INK, PAPER, RULE = "#1A1A1A", "#FAF8F3", "#D9D4C7"
ACENTO, ACENTO_TXT = "#BE7A2F", "#98642A"
GRIS = "#6B6B6B"

NOMBRES = {
    "rapm": "RAPM", "pm_bruto": "+/- bruto", "apm": "APM (λ = 1)", "on_off": "On/off",
}  # fmt: skip


def estilo() -> None:
    mpl.rcParams.update(
        {
            "figure.facecolor": PAPER, "axes.facecolor": PAPER, "savefig.facecolor": PAPER,
            "text.color": INK, "axes.labelcolor": INK, "axes.edgecolor": INK,
            "xtick.color": INK, "ytick.color": INK, "grid.color": RULE,
            "font.family": "sans-serif",
            "font.sans-serif": ["Inter", "IBM Plex Sans", "Helvetica Neue", "Arial", "DejaVu Sans"],
            "axes.spines.top": False, "axes.spines.right": False,
            "axes.titlelocation": "left", "axes.titleweight": "bold", "axes.titlesize": 13,
            "axes.grid": True, "axes.axisbelow": True, "grid.linewidth": 0.5,
            "legend.frameon": False, "savefig.dpi": 200, "savefig.bbox": "tight",
        }
    )  # fmt: skip


def _coma(x: float, nd: int = 1) -> str:
    return f"{x:.{nd}f}".replace(".", ",").replace("-", "−")


def _fmt(nd: int = 0) -> FuncFormatter:
    return FuncFormatter(lambda v, _: _coma(v, nd))


def _nota(fig: Figure, texto: str) -> None:
    """Nota al pie pegada al borde inferior; reserva margen según su número de líneas."""
    lineas = texto.count("\n") + 1
    base = 0.035 + 0.03 * lineas
    fig.tight_layout(rect=(0, base, 1, 1))
    fig.text(0.01, 0.012, texto, ha="left", va="bottom", fontsize=8, color=GRIS)


def fig_validacion(vb: pd.DataFrame, partidos: int, temporadas: int) -> Figure:
    """r² fuera de muestra de cada valoración con su IC90 (bootstrap por partidos)."""
    estilo()
    v = vb.assign(nombre=vb.valoracion.map(NOMBRES)).sort_values("r2")
    fig, ax = plt.subplots(figsize=(7, 3.4))
    for y, r in enumerate(v.itertuples()):
        es_rapm = r.valoracion == "rapm"
        c, ct = (ACENTO, ACENTO_TXT) if es_rapm else (GRIS, GRIS)
        lo, hi = r.ic90_bajo * 100, r.ic90_alto * 100
        ax.plot([lo, hi], [y, y], color=c, lw=2, solid_capstyle="round")
        ax.plot(r.r2 * 100, y, "o", ms=9, color=c, mec=PAPER, mew=2, zorder=3)
        ax.text(hi + 0.012, y, f"{_coma(r.r2 * 100, 2)} %", va="center", fontsize=9,
                color=ct, fontweight="bold")  # fmt: skip
    ax.set_yticks(range(len(v)), v.nombre)
    ax.get_yticklabels()[-1].set_fontweight("bold")
    ax.set_xlim(0, v.ic90_alto.max() * 100 + 0.12)
    ax.set_ylim(-0.6, len(v) - 0.4)
    ax.xaxis.set_major_formatter(_fmt(1))
    ax.grid(axis="y", visible=False)
    ax.set_xlabel("r² del margen del stint, fuera de muestra (%)")
    ax.set_title("¿Qué valoración predice mejor el margen de la temporada siguiente?")
    _nota(fig, f"Punto: r². Línea: IC al 90% (bootstrap de partidos). {temporadas} temporadas de "
              f"prueba, {partidos:,} partidos.".replace(",", "."))  # fmt: skip
    return fig


def fig_temporadas(df: pd.DataFrame) -> Figure:
    """r² del RAPM y del +/- bruto en cada temporada de prueba (entrenando con las 3 previas)."""
    estilo()
    d = df.sort_values("prueba", ascending=False).reset_index(drop=True)
    fig, ax = plt.subplots(figsize=(7, 3.8))
    for y, r in d.iterrows():
        ax.plot([r.r2_pm_bruto * 100, r.r2_rapm * 100], [y, y], color=RULE, lw=2.5, zorder=1)
        ax.plot(r.r2_pm_bruto * 100, y, "o", ms=9, color=GRIS, mec=PAPER, mew=2, zorder=3)
        ax.plot(r.r2_rapm * 100, y, "o", ms=9, color=ACENTO, mec=PAPER, mew=2, zorder=3)
    ax.set_yticks(range(len(d)), [t.replace("_", "/") for t in d.prueba])
    ax.set_ylim(-0.6, len(d) - 0.4)
    ax.xaxis.set_major_formatter(_fmt(1))
    ax.grid(axis="y", visible=False)
    ax.set_xlim(0, max(d.r2_rapm.max(), d.r2_pm_bruto.max()) * 100 * 1.1)
    ax.set_xlabel("r² del margen del stint, fuera de muestra (%)")
    gana = int((d.r2_rapm > d.r2_pm_bruto).sum())
    ax.set_title(f"El RAPM supera al +/- bruto en {gana} de {len(d)} temporadas")
    ax.plot([], [], "o", color=ACENTO, label="RAPM", ms=8)
    ax.plot([], [], "o", color=GRIS, label="+/- bruto", ms=8)
    ax.legend(loc="lower right", ncols=2)
    _nota(
        fig, "Cada valoración se estima con las 3 temporadas anteriores a la temporada de prueba."
    )
    return fig


def fig_ranking(rk: pd.DataFrame, n: int = 20) -> Figure:
    """Top ``n`` del RAPM con su IC90; acento si el intervalo excluye el cero."""
    estilo()
    t = rk.head(n).iloc[::-1].reset_index(drop=True)
    fuera = (t.rapm_ic_bajo > 0) | (t.rapm_ic_alto < 0)
    fig, ax = plt.subplots(figsize=(7, 0.32 * len(t) + 1.2))
    ax.axvline(0, color=INK, lw=0.8)
    for y, r in t.iterrows():
        c = ACENTO if fuera[y] else GRIS
        ax.plot([r.rapm_ic_bajo, r.rapm_ic_alto], [y, y], color=c, lw=2, solid_capstyle="round")
        ax.plot(r.rapm, y, "o", ms=8, color=c, mec=PAPER, mew=2, zorder=3)
        ax.text(r.rapm_ic_alto + 0.15, y, _coma(r.rapm), va="center", fontsize=8, color=GRIS)
    etiquetas = [f"{r.nombre}  ·  {r.equipo}" for r in t.itertuples()]
    ax.set_yticks(range(len(t)), etiquetas, fontsize=8.5)
    ax.set_ylim(-0.7, len(t) - 0.3)
    ax.xaxis.set_major_formatter(_fmt(0))
    ax.grid(axis="y", visible=False)
    ax.set_xlabel("RAPM (puntos por 100 posesiones sobre la media de la liga)")
    ax.set_title(f"Los {len(t)} mejores RAPM de la ACB, 2023/24-2025/26")
    if fuera.all():
        resumen = f"En los {len(t)}, el IC al 90% excluye el cero."
    else:
        ax.plot([], [], "o", color=ACENTO, label="IC al 90% sin el cero")
        ax.plot([], [], "o", color=GRIS, label="IC al 90% con el cero")
        ax.legend(loc="lower right")
        resumen = ""
    _nota(
        fig,
        f"Al menos 1.500 posesiones. Línea: IC al 90% (bootstrap de partidos). {resumen}\n"
        "El IC no corrige la selección: al elegir a los mejores, sus valores salen sobreestimados.",
    )
    return fig


_POSICIONES = (
    (6, 4, "left"), (6, -11, "left"), (-6, 4, "right"), (-6, -11, "right"),
    (6, 15, "left"), (6, -22, "left"), (-6, 15, "right"), (-6, -22, "right"),
    (14, -14, "left"), (14, 14, "left"), (-14, -14, "right"), (-14, 14, "right"),
    (6, -34, "left"), (6, 26, "left"), (-6, -34, "right"), (-6, 26, "right"),
)  # fmt: skip


def _etiquetas(ax, df: pd.DataFrame, x: str, y: str) -> None:
    """Etiqueta cada punto en la primera posición libre (dentro de los ejes, sin solapes).

    Una etiqueta esquiva los textos ya colocados y los marcadores de los demás puntos
    etiquetados, para que nunca quede pegada al punto de otro jugador. Si no puede quedar
    pegada a su punto, se une a él con una línea guía fina.
    """
    ax.figure.canvas.draw()
    rend = ax.figure.canvas.get_renderer()
    ejes = ax.get_window_extent(rend)
    guia = {"arrowstyle": "-", "color": GRIS, "lw": 0.6, "shrinkA": 0, "shrinkB": 3}
    filas = list(df.sort_values(y, ascending=False).itertuples())
    marcadores = []
    for r in filas:  # caja de ~14 px alrededor de cada marcador, en coordenadas de pantalla
        px, py = ax.transData.transform((getattr(r, x), getattr(r, y)))
        marcadores.append(Bbox.from_extents(px - 7, py - 7, px + 7, py + 7))
    puestas = []

    def poner(r, dx, dy, ha, con_guia):
        return ax.annotate(r.nombre, (getattr(r, x), getattr(r, y)), xytext=(dx, dy), ha=ha,
                           textcoords="offset points", fontsize=8, color=INK,
                           arrowprops=guia if con_guia else None)  # fmt: skip

    for k, r in enumerate(filas):
        ajenos = [m for j, m in enumerate(marcadores) if j != k]
        for i, (dx, dy, ha) in enumerate(_POSICIONES):
            t = poner(r, dx, dy, ha, con_guia=i > 0)
            # solo el texto (Annotation.get_window_extent incluye la flecha guía); antes
            # hay que resolver su posición respecto al punto
            t.update_positions(rend)
            caja = Text.get_window_extent(t, rend).expanded(1.04, 1.15)
            en_x = ejes.x0 <= caja.x0 and caja.x1 <= ejes.x1
            en_y = ejes.y0 <= caja.y0 and caja.y1 <= ejes.y1
            libre = not any(caja.overlaps(c) for c in puestas + ajenos)
            if en_x and en_y and libre:
                puestas.append(caja)
                break
            t.remove()
        else:  # ninguna posición libre: se deja la primera
            poner(r, *_POSICIONES[0], con_guia=False)


def fig_pm_vs_rapm(rk: pd.DataFrame, n_etiq: int = 7) -> Figure:
    """+/- bruto frente a RAPM: quién sube y quién baja al ajustar por compañeros y rivales."""
    estilo()
    b, a = np.polyfit(rk.pm_bruto, rk.rapm, 1)
    res = rk.rapm - (a + b * rk.pm_bruto)
    sel = pd.concat(
        [rk.loc[res.nlargest(n_etiq // 2 + 1).index], rk.loc[res.nsmallest(n_etiq // 2 + 1).index]]
    )
    fig, ax = plt.subplots(figsize=(7, 5.2))
    ax.axhline(0, color=INK, lw=0.6)
    ax.axvline(0, color=INK, lw=0.6)
    xs = np.array([rk.pm_bruto.min(), rk.pm_bruto.max()])
    ax.plot(xs, a + b * xs, color=RULE, lw=1.5, zorder=1)
    ax.scatter(rk.pm_bruto, rk.rapm, s=26, color=GRIS, ec=PAPER, lw=1, zorder=2)
    ax.scatter(sel.pm_bruto, sel.rapm, s=34, color=ACENTO, ec=PAPER, lw=1, zorder=3)
    _etiquetas(ax, sel, "pm_bruto", "rapm")
    ax.xaxis.set_major_formatter(_fmt(0))
    ax.yaxis.set_major_formatter(_fmt(0))
    ax.set_xlabel("+/- bruto con el jugador en pista (por 100 posesiones)")
    ax.set_ylabel("RAPM (por 100 posesiones)")
    ax.set_title("El +/- bruto y el RAPM coinciden en lo grueso, no en los casos concretos")
    r = rk.pm_bruto.corr(rk.rapm)
    ax.text(
        0.02,
        0.97,
        f"Correlación: {_coma(r, 2)}",
        transform=ax.transAxes,
        va="top",
        fontsize=9,
        color=GRIS,
    )
    _nota(
        fig, "En acento, los jugadores más alejados de la recta (los que más cambian al ajustar)."
    )
    return fig


def fig_ataque_defensa(rk: pd.DataFrame, n_etiq: int = 9) -> Figure:
    """RAPM ofensivo frente a defensivo (ambos: positivo = mejor)."""
    estilo()
    sel = pd.concat(
        [rk.head(n_etiq // 2 + 1), rk.nlargest(2, "orapm"), rk.nlargest(2, "drapm"), rk.tail(2)]
    ).drop_duplicates("player_id")
    fig, ax = plt.subplots(figsize=(7, 5.2))
    ax.axhline(0, color=INK, lw=0.6)
    ax.axvline(0, color=INK, lw=0.6)
    ax.scatter(rk.orapm, rk.drapm, s=26, color=GRIS, ec=PAPER, lw=1, zorder=2)
    ax.scatter(sel.orapm, sel.drapm, s=34, color=ACENTO, ec=PAPER, lw=1, zorder=3)
    _etiquetas(ax, sel, "orapm", "drapm")
    ax.xaxis.set_major_formatter(_fmt(0))
    ax.yaxis.set_major_formatter(_fmt(0))
    ax.set_xlabel("RAPM ofensivo (puntos por 100 posesiones)")
    ax.set_ylabel("RAPM defensivo (puntos por 100 posesiones)")
    ax.set_title("Ataque y defensa por separado")
    _nota(fig, "Positivo = mejor que la media de la liga. Jugadores con al menos 1.500 posesiones.")
    return fig
