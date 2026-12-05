"""Enchaînement complet : lecture → dédoublonnage → fusion → statistiques."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .dedoublonnage import SEUIL_FUSION, PaireAVerifier, dedoublonner
from .fusion import Client, fusionner
from .lecture import Enregistrement, RapportLecture, lire_fichier


@dataclass
class Bilan:
    clients: list[Client]
    groupes: list[list[Enregistrement]]
    a_verifier: list[PaireAVerifier]
    lectures: list[RapportLecture]
    enregistrements: list[Enregistrement]

    @property
    def stats(self) -> dict[str, int]:
        e = self.enregistrements
        return {
            "Lignes lues": sum(r.lignes for r in self.lectures),
            "Lignes exploitables": len(e),
            "Clients uniques": len(self.clients),
            "Doublons fusionnés": len(e) - len(self.clients),
            "Clients présents dans plusieurs sources": sum(
                len({s.split(":")[0] for s in c.sources}) > 1 for c in self.clients),
            "Téléphones remis au format": sum(
                1 for x in e if x.telephone and x.brut.get("telephone") and x.telephone != x.brut["telephone"]),
            "E-mails remis au format": sum(
                1 for x in e if x.email and x.brut.get("email") and x.email != x.brut["email"]),
            "Codes postaux corrigés (0 manquant)": sum(
                1 for x in e if x.code_postal and len(x.brut.get("code_postal", "").removesuffix(".0")) == 4),
            "Fiches avec une anomalie restante": sum(1 for c in self.clients if c.anomalies),
            "Rapprochements à vérifier": len(self.a_verifier),
        }


def traiter(fichiers: list[Path], seuil: float = SEUIL_FUSION) -> Bilan:
    enregistrements, lectures = [], []
    for f in fichiers:
        lignes, rapport = lire_fichier(f)
        enregistrements += lignes
        lectures.append(rapport)

    resultat = dedoublonner(enregistrements, seuil)
    # Ordre stable : par nom d'entreprise, pour un fichier de sortie lisible.
    groupes = sorted(resultat.groupes, key=lambda g: min(e.cle_societe or e.nom.lower() for e in g))
    clients = [fusionner(g, i) for i, g in enumerate(groupes, start=1)]
    return Bilan(clients, groupes, resultat.a_verifier, lectures, enregistrements)
