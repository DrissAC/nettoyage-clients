"""Mesure la qualité du dédoublonnage sur les données de démo.

On compare les paires d'enregistrements regroupées par l'outil aux paires qui
désignent vraiment le même client (donnees_demo/verite_terrain.csv) :

- précision : parmi les fusions faites, combien sont justes ?
- rappel    : parmi les vrais doublons, combien ont été trouvés ?

Usage : python scripts/evaluer.py [--seuil 90]
"""

from __future__ import annotations

import argparse
import sys
from itertools import combinations
from pathlib import Path

import pandas as pd

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE))
from nettoyage_clients.pipeline import traiter  # noqa: E402

DEMO = RACINE / "donnees_demo"


def paires(groupes: dict) -> set:
    return {tuple(sorted(p)) for membres in groupes.values() for p in combinations(membres, 2)}


def main() -> None:
    a = argparse.ArgumentParser()
    a.add_argument("--seuil", type=float, default=90)
    args = a.parse_args()

    verite = pd.read_csv(DEMO / "verite_terrain.csv")
    attendu = {}
    for v in verite.itertuples():
        attendu.setdefault(v.client_reel, []).append(f"{v.fichier}:{v.ligne}")

    fichiers = sorted(f for f in DEMO.iterdir() if f.suffix in (".csv", ".xlsx") and f.name != "verite_terrain.csv")
    bilan = traiter(fichiers, args.seuil)
    obtenu = {c.id: c.sources for c in bilan.clients}

    vrai, trouve = paires(attendu), paires(obtenu)
    justes = vrai & trouve
    precision = len(justes) / len(trouve) if trouve else 1
    rappel = len(justes) / len(vrai) if vrai else 1

    print(f"Clients réels : {len(attendu)} · clients trouvés : {len(obtenu)}")
    print(f"Précision : {precision:.1%}  ({len(trouve) - len(justes)} fusion(s) à tort)")
    print(f"Rappel    : {rappel:.1%}  ({len(vrai) - len(justes)} doublon(s) manqué(s))")

    source_vers_client = {s: c for c, ss in attendu.items() for s in ss}
    for a_, b_ in sorted(trouve - vrai)[:10]:
        print(f"  ✗ fusion à tort : {a_} ({source_vers_client[a_]}) + {b_} ({source_vers_client[b_]})")
    for a_, b_ in sorted(vrai - trouve)[:10]:
        print(f"  ✗ manqué : {a_} + {b_} ({source_vers_client[a_]})")


if __name__ == "__main__":
    main()
