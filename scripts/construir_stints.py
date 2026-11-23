"""PBP en bruto -> stints validados contra el boxscore.

Uso: ``uv run python scripts/construir_stints.py 2025_26``

Escribe ``data/stints/acb_stints_<temporada>.parquet`` (solo partidos que validan) y
``data/stints/validacion_<temporada>.csv`` (una fila por partido, con el motivo si se descarta).
"""

from __future__ import annotations

import argparse
import gzip
import json
from pathlib import Path

import pandas as pd

from rapm import boxscore
from rapm.stints import reconstruir_partido, validar_contra_boxscore

RAIZ = Path(__file__).resolve().parents[1] / "data"


def leer(ruta: Path):
    with gzip.open(ruta, "rt", encoding="utf-8") as f:
        return json.load(f)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("temporada")
    a = ap.parse_args()
    carpeta = RAIZ / "raw" / a.temporada
    cal = pd.DataFrame(leer(carpeta / "calendario.json.gz")).set_index("match_id")
    stints, informe, jugadores = [], [], []
    for ruta in sorted(carpeta.glob("pbp_*.json.gz")):
        mid = int(ruta.name.split("_")[1].split(".")[0])
        rb = carpeta / f"boxscore_{mid}.json.gz"
        fila = {"match_id": mid, "jornada": cal.jornada.get(mid), "motivo": ""}
        crudo = leer(ruta) or {}
        plays = crudo.get("plays", [])
        if not plays or not rb.exists():
            informe.append(
                {**fila, "valido": False, "motivo": "sin PBP" if not plays else "sin box"}
            )
            continue
        bs = leer(rb)
        jugadores.extend(boxscore.nombres(bs))
        lados = boxscore.lados(bs, crudo["homeTeam"]["id"])
        df, diag = reconstruir_partido(plays, mid, lados)
        box = boxscore.jugadores(bs)
        v = validar_contra_boxscore(df, box)
        margen = int((df.pts_local - df.pts_visitante).sum())
        esperado = cal.pts_local.get(mid, 0) - cal.pts_visitante.get(mid, 0)
        motivo = []
        if v["minutos_mal"]:
            motivo.append(f"minutos:{v['minutos_mal']}")
        if v["pm_mal"]:
            motivo.append(f"pm:{v['pm_mal']}")
        if margen != esperado:
            motivo.append(f"margen:{margen}!={esperado}")
        if diag["sale_sin_estar"] or diag["entra_ya_en_pista"]:
            motivo.append(f"cambios:{diag['sale_sin_estar']}/{diag['entra_ya_en_pista']}")
        informe.append({**fila, "valido": not motivo, "motivo": ";".join(motivo), **diag})
        if not motivo:
            stints.append(df)
    out = RAIZ / "stints"
    out.mkdir(parents=True, exist_ok=True)
    if jugadores:  # todos los partidos descargados, no solo los que validan
        pd.DataFrame(jugadores).groupby(
            ["player_id", "nombre", "equipo"], as_index=False
        ).minutos.sum().to_csv(out / f"jugadores_{a.temporada}.csv", index=False)
    inf = pd.DataFrame(informe)
    inf.to_csv(out / f"validacion_{a.temporada}.csv", index=False)
    if stints:
        todo = pd.concat(stints, ignore_index=True)
        for c in ("local", "visitante"):
            todo[c] = todo[c].apply(list)
        todo.to_parquet(out / f"acb_stints_{a.temporada}.parquet", index=False)
    n = len(inf)
    ok = int(inf.valido.sum()) if n else 0
    print(f"{a.temporada}: {ok}/{n} partidos validan ({ok / max(n, 1):.1%}); stints: "
          f"{sum(len(s) for s in stints)}")  # fmt: skip
    if n - ok:
        print(inf[~inf.valido][["match_id", "jornada", "motivo"]].head(15).to_string(index=False))


if __name__ == "__main__":
    main()
