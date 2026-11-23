"""Descarga el jugada a jugada y el boxscore de la liga regular de una temporada de la ACB.

Uso: ``uv run --extra descarga python scripts/descargar.py 2025_26 [--limite N] [--pausa S]``

Acceso manual y moderado a api2.acb.com: una petición cada ``--pausa`` segundos (2,5 por
defecto), caché en ``data/raw/<temporada>/`` (lo ya descargado no se vuelve a pedir, así que se
puede interrumpir y reanudar) y parada inmediata si la API rechaza las peticiones. La API
devuelve 401 a las llamadas directas, así que se replican los headers de una navegación real a
acb.com (mismo enfoque que ``basketmatica-core``). Los datos en bruto no se versionan.
"""

from __future__ import annotations

import argparse
import gzip
import json
import sys
import time
from pathlib import Path

BASE = "https://api2.acb.com/api"
RAIZ = Path(__file__).resolve().parents[1] / "data" / "raw"
UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
)
EXCLUIR_HEADERS = {"host", ":authority", ":method", ":path", ":scheme", "content-length"}
FINALIZADO = {"FINALIZED", "FINISHED", "FINAL", "ENDED"}


class ApiRechaza(RuntimeError):
    """La API deja de responder con normalidad: se para para no insistir."""


def guardar(ruta: Path, obj) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    tmp = ruta.with_suffix(ruta.suffix + ".tmp")
    with gzip.open(tmp, "wt", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False)
    tmp.replace(ruta)


def leer(ruta: Path):
    with gzip.open(ruta, "rt", encoding="utf-8") as f:
        return json.load(f)


class Cliente:
    def __init__(self, pw, pausa: float):
        self.pausa = pausa
        self.headers: dict[str, str] = {}
        self.n = 0
        self.browser = pw.chromium.launch(headless=True)
        self.page = self.browser.new_context(user_agent=UA).new_page()
        self.page.on("request", self._captura)
        self._sesion()

    def _captura(self, req) -> None:
        if "api2.acb.com" in req.url and not self.headers:
            self.headers = {
                k: v for k, v in req.headers.items() if k.lower() not in EXCLUIR_HEADERS
            }

    def _sesion(self) -> None:
        self.headers = {}
        try:
            self.page.goto(
                "https://www.acb.com/calendario", wait_until="networkidle", timeout=45000
            )
        except Exception as e:  # noqa: BLE001 - la navegación puede agotar el tiempo y seguir valiendo
            print(f"  aviso navegación: {e}", flush=True)
        self.page.wait_for_timeout(2000)
        if not self.headers:
            raise ApiRechaza("no se capturaron headers de api2.acb.com al abrir acb.com/calendario")

    def get(self, ruta: str):
        espera = [10, 30, 90]
        renovada = False
        for intento in range(len(espera) + 1):
            time.sleep(self.pausa)
            self.n += 1
            r = self.page.request.get(f"{BASE}/{ruta}", headers=self.headers)
            if r.ok:
                return r.json()
            if r.status in (401, 403) and not renovada:
                renovada = True
                print(f"  HTTP {r.status}: renuevo la sesión", flush=True)
                self._sesion()
                continue
            if r.status in (401, 403):
                raise ApiRechaza(f"HTTP {r.status} persistente en {ruta}")
            if r.status == 404:
                return None
            if r.status in (429,) or r.status >= 500:
                if intento < len(espera):
                    print(f"  HTTP {r.status}: espero {espera[intento]} s", flush=True)
                    time.sleep(espera[intento])
                    continue
            raise ApiRechaza(f"HTTP {r.status} en {ruta}")
        raise ApiRechaza(f"sin respuesta válida en {ruta}")

    def cerrar(self) -> None:
        self.browser.close()


def calendario(cli: Cliente, temporada: str, carpeta: Path) -> list[dict]:
    ruta = carpeta / "calendario.json.gz"
    if ruta.exists():
        return leer(ruta)
    inicio = int(temporada.split("_")[0])
    comp = cli.get("matchdata/Menu/competition-data?competitionIds=1")
    ed = next(
        (e for e in comp["competitions"][0]["editions"] if e["seasonStartYear"] == inicio), None
    )
    if ed is None:
        raise SystemExit(f"La API no tiene la edición que empieza en {inicio}")
    rondas = [r for r in ed["rounds"] if r["subphaseId"] is None and r["roundNumber"] is not None]
    print(f"edición {ed['id']}: {len(rondas)} jornadas de liga regular", flush=True)
    partidos = []
    for r in rondas:
        d = cli.get(f"seasondata/Competition/matches?competitionId=1&roundId={r['id']}") or {}
        equipos = {t["id"]: t for t in d.get("teams", [])}
        for m in d.get("matches", []):
            ht, at = equipos.get(m.get("homeTeamId")), equipos.get(m.get("awayTeamId"))
            if not ht or ht.get("editionId") != ed["id"] or ht.get("competitionId") != 1:
                continue  # el roundId ignora competitionId: nos quedamos solo con la liga
            partidos.append({
                "match_id": m["id"], "jornada": r["roundNumber"], "estado": m.get("matchStatus"),
                "local": ht["fullName"], "visitante": (at or {}).get("fullName"),
                "pts_local": m.get("homeScore"), "pts_visitante": m.get("awayScore"),
                "fecha": m.get("startDateTime"), "edicion": ed["id"],
            })  # fmt: skip
    if not partidos:
        raise ApiRechaza(f"calendario vacío para {temporada}: no se guarda")
    guardar(ruta, partidos)
    return partidos


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("temporada", help="p. ej. 2025_26")
    ap.add_argument("--limite", type=int, default=None, help="máximo de partidos nuevos")
    ap.add_argument("--pausa", type=float, default=2.5, help="segundos entre peticiones")
    a = ap.parse_args()
    from playwright.sync_api import sync_playwright

    carpeta = RAIZ / a.temporada
    nuevos = ya = vacios = 0
    t0 = time.time()
    with sync_playwright() as pw:
        cli = Cliente(pw, a.pausa)
        try:
            cal = calendario(cli, a.temporada, carpeta)
            fin = [p for p in cal if (p["estado"] or "").upper() in FINALIZADO]
            print(f"{len(cal)} partidos en el calendario, {len(fin)} finalizados", flush=True)
            for i, p in enumerate(fin, 1):
                mid = p["match_id"]
                rp, rb = carpeta / f"pbp_{mid}.json.gz", carpeta / f"boxscore_{mid}.json.gz"
                if rp.exists() and rb.exists():
                    ya += 1
                    continue
                if a.limite is not None and nuevos >= a.limite:
                    break
                if not rp.exists():
                    pbp = cli.get(f"matchdata/PlayByPlay/play-by-play?matchId={mid}")
                    guardar(rp, pbp)
                    if not (pbp or {}).get("plays"):
                        vacios += 1
                        print(f"  AVISO partido {mid}: PBP vacío", flush=True)
                if not rb.exists():
                    guardar(rb, cli.get(f"matchdata/Result/boxscores?matchId={mid}"))
                nuevos += 1
                if nuevos % 10 == 0 or nuevos == 1:
                    seg = time.time() - t0
                    print(f"[{i}/{len(fin)}] nuevos={nuevos} ya={ya} vacíos={vacios} "
                          f"peticiones={cli.n} {seg / 60:.1f} min", flush=True)  # fmt: skip
        except ApiRechaza as e:
            print(f"PARADO: {e}. Lo ya descargado queda en caché; reanuda más tarde.", flush=True)
            sys.exit(2)
        finally:
            cli.cerrar()
    print(f"FIN {a.temporada}: nuevos={nuevos} ya_en_caché={ya} pbp_vacíos={vacios}", flush=True)


if __name__ == "__main__":
    main()
