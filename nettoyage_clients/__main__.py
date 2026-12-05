"""Ligne de commande.

    python -m nettoyage_clients donnees/*.csv donnees/*.xlsx -o clients_propres.xlsx --sqlite clients.db
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

from .dedoublonnage import SEUIL_FUSION
from .export import exporter_excel, exporter_sqlite
from .pipeline import traiter


def main() -> int:
    p = argparse.ArgumentParser(prog="nettoyage_clients",
                                description="Fusionne, nettoie et dédoublonne des fichiers clients CSV / Excel.")
    p.add_argument("fichiers", nargs="+", type=Path, help="Fichiers CSV ou Excel (ou un dossier)")
    p.add_argument("-o", "--sortie", type=Path, default=Path("clients_propres.xlsx"), help="Classeur Excel produit")
    p.add_argument("--sqlite", type=Path, help="Écrit aussi une base SQLite (tables clients et sources)")
    p.add_argument("--seuil", type=float, default=SEUIL_FUSION,
                   help="Similarité minimale des noms pour fusionner, de 0 à 100 (défaut : %(default)s)")
    a = p.parse_args()

    fichiers = []
    for f in a.fichiers:
        if f.is_dir():
            fichiers += sorted(x for x in f.iterdir() if x.suffix.lower() in (".csv", ".xlsx", ".xls"))
        elif f.exists():
            fichiers.append(f)
        else:
            print(f"Introuvable : {f}", file=sys.stderr)
            return 1
    fichiers = [f for f in fichiers if f.name != "verite_terrain.csv"]
    if not fichiers:
        print("Aucun fichier CSV ou Excel.", file=sys.stderr)
        return 1

    debut = time.perf_counter()
    bilan = traiter(fichiers, a.seuil)
    for r in bilan.lectures:
        print(f"✓ {r.fichier} : {r.lignes} lignes · colonnes reconnues : {', '.join(sorted(set(r.colonnes.values())))}")
        if r.ignorees:
            print(f"    colonnes ignorées : {', '.join(r.ignorees)}")

    exporter_excel(bilan, a.sortie)
    if a.sqlite:
        exporter_sqlite(bilan, a.sqlite)

    print(f"\nTerminé en {time.perf_counter() - debut:.1f} s")
    for k, v in bilan.stats.items():
        print(f"  {k:<42} {v}")
    print(f"→ {a.sortie}" + (f" et {a.sqlite}" if a.sqlite else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
