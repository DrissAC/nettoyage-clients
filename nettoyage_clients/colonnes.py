"""Reconnaissance des colonnes : chaque export nomme ses colonnes à sa façon."""

from __future__ import annotations

import re
import unicodedata

# Champ standard → noms de colonnes rencontrés (comparés sans accents ni ponctuation).
SYNONYMES = {
    "societe": ["raison sociale", "societe", "entreprise", "company", "organisation", "client", "nom entreprise"],
    "siret": ["siret", "siren", "n siret", "numero siret"],
    "contact": ["contact", "nom complet", "full name", "interlocuteur"],
    "prenom": ["prenom", "first name", "firstname"],
    "nom": ["nom", "last name", "lastname", "nom de famille"],
    "email": ["email", "e mail", "mail", "courriel", "adresse mail", "adresse email"],
    "telephone": ["telephone", "tel", "tel fixe", "portable", "mobile", "phone", "numero"],
    "adresse": ["adresse", "address", "rue", "adresse postale"],
    "code_postal": ["code postal", "cp", "zip", "zip code", "postal code"],
    "ville": ["ville", "city", "commune", "localite"],
    "date": ["date", "date de creation", "cree le", "created at", "rencontre le", "date de contact", "date inscription"],
}


def _cle(texte: str) -> str:
    sans_accents = "".join(
        c for c in unicodedata.normalize("NFD", str(texte)) if unicodedata.category(c) != "Mn"
    )
    return re.sub(r"[^a-z0-9]+", " ", sans_accents.lower()).strip()


_INDEX = {_cle(nom): champ for champ, noms in SYNONYMES.items() for nom in noms}


def reconnaitre_colonnes(colonnes) -> tuple[dict[str, str], list[str]]:
    """Retourne ({colonne d'origine: champ standard}, [colonnes non reconnues])."""
    correspondance, inconnues, deja = {}, [], set()
    for col in colonnes:
        champ = _INDEX.get(_cle(col))
        if champ and champ not in deja:
            correspondance[col] = champ
            deja.add(champ)
        else:
            inconnues.append(col)
    return correspondance, inconnues
