"""Lecture des fichiers CSV / Excel et normalisation de chaque ligne."""

from __future__ import annotations

import csv
from dataclasses import dataclass, field
from datetime import date as Date
from pathlib import Path

import pandas as pd

from . import normalisation as N
from .colonnes import reconnaitre_colonnes


@dataclass
class Enregistrement:
    """Une ligne d'un fichier source, normalisée."""

    fichier: str
    ligne: int  # numéro de ligne dans le fichier (en-tête = ligne 1)
    societe: str = ""
    forme: str = ""
    siret: str = ""
    prenom: str = ""
    nom: str = ""
    email: str = ""
    telephone: str = ""
    adresse: str = ""
    code_postal: str = ""
    ville: str = ""
    date: Date | None = None
    anomalies: list[str] = field(default_factory=list)
    brut: dict = field(default_factory=dict)  # valeurs d'origine, pour l'audit

    @property
    def source(self) -> str:
        return f"{self.fichier}:{self.ligne}"

    @property
    def cle_societe(self) -> str:
        return N.cle_comparaison(self.societe)

    @property
    def cle_lieu(self) -> str:
        return self.code_postal or N.cle_comparaison(self.ville)


@dataclass
class RapportLecture:
    fichier: str
    lignes: int
    colonnes: dict[str, str]
    ignorees: list[str]


def _lire_table(chemin: Path) -> pd.DataFrame:
    if chemin.suffix.lower() in (".xlsx", ".xls"):
        return pd.read_excel(chemin, dtype=str)
    with open(chemin, encoding="utf-8-sig", errors="replace") as f:
        echantillon = f.read(4096)
    try:
        sep = csv.Sniffer().sniff(echantillon, delimiters=";,\t|").delimiter
    except csv.Error:
        sep = ";" if echantillon.count(";") > echantillon.count(",") else ","
    return pd.read_csv(chemin, sep=sep, dtype=str, encoding="utf-8-sig", keep_default_na=False)


def lire_fichier(chemin: Path) -> tuple[list[Enregistrement], RapportLecture]:
    df = _lire_table(chemin)
    correspondance, ignorees = reconnaitre_colonnes(df.columns)
    df = df.rename(columns=correspondance)
    enregistrements = []

    for i, ligne in enumerate(df.to_dict("records")):
        e = Enregistrement(fichier=chemin.name, ligne=i + 2)
        e.brut = {k: N.texte(v) for k, v in ligne.items() if k in correspondance.values()}

        e.societe, e.forme, _ = N.societe(ligne.get("societe"))
        e.prenom, e.nom = N.personne(ligne.get("prenom")), N.personne(ligne.get("nom"))
        if not (e.prenom or e.nom) and "contact" in ligne:
            e.prenom, e.nom = N.separer_contact(ligne["contact"])
        e.adresse = N.texte(ligne.get("adresse"))
        e.ville = N.ville(ligne.get("ville"))

        for champ, fonction in (("email", N.email), ("telephone", N.telephone),
                                ("code_postal", N.code_postal), ("siret", N.siret), ("date", N.date_)):
            valeur, anomalie = fonction(ligne.get(champ))
            setattr(e, champ, valeur)
            if anomalie:
                e.anomalies.append(anomalie)

        if not (e.societe or e.nom or e.email):
            continue  # ligne vide
        enregistrements.append(e)

    return enregistrements, RapportLecture(chemin.name, len(df), correspondance, ignorees)
