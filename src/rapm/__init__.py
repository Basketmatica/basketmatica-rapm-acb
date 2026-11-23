"""RAPM de la ACB: stints del jugada a jugada + regresión ridge."""

SEMILLA = 2026
N_BOOT = 1000
LAMBDAS = (300, 1000, 3000, 10000, 30000)

TEMPORADAS = (
    "2016_17", "2017_18", "2018_19", "2019_20", "2020_21",
    "2021_22", "2022_23", "2023_24", "2024_25", "2025_26",
)  # fmt: skip
VENTANA_PRINCIPAL = ("2023_24", "2024_25", "2025_26")  # las 3 últimas temporadas cerradas
MIN_POS_RANKING = 1500  # posesiones mínimas para aparecer en los rankings (se ajusta con todos)
