"""Fusion d'un groupe d'enregistrements en une fiche client unique."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from datetime import date

from rapidfuzz import fuzz

from . import normalisation as N
from .lecture import Enregistrement

CHAMPS = ["societe", "forme", "siret", "prenom", "nom", "email", "telephone", "adresse", "code_postal", "ville"]


@dataclass
class Client:
    id: str
    valeurs: dict
    premier_contact: date | None
    dernier_contact: date | None
    sources: list[str]
    anomalies: list[str] = field(default_factory=list)
    divergences: list[str] = field(default_factory=list)


def _choisir(valeurs: list[tuple[str, date | None]], champ: str, domaines: frozenset = frozenset()) -> tuple[str, bool]:
    """La valeur la plus fréquente ; à égalité, la plus récente. Renvoie (valeur, divergence ?)."""
    remplies = [(v, d) for v, d in valeurs if v]
    if not remplies:
        return "", False
    # On compare sur une forme simplifiée pour ne pas compter « Lyon » et « LYON » comme deux valeurs.
    simplifie = (lambda v: N.cle_comparaison(v)) if champ not in ("email", "siret", "telephone") else (lambda v: v)
    compte = Counter(simplifie(v) for v, _ in remplies)
    meilleur = max(compte.values())
    candidates = [(v, d) for v, d in remplies if compte[simplifie(v)] == meilleur]
    if champ in ("societe", "ville", "adresse") and len({simplifie(v) for v, _ in candidates}) > 1:
        # À fréquence égale, on garde la variante la plus proche de toutes les autres
        # (une faute de frappe est isolée), puis celle qui figure dans le domaine e-mail.
        def score(v):
            proximite = sum(fuzz.ratio(simplifie(v), simplifie(w)) for w, _ in remplies)
            dans_domaine = any(simplifie(v).replace(" ", "") in dom for dom in domaines)
            return (dans_domaine, proximite)
        candidates.sort(key=lambda vd: (score(vd[0]), vd[1] or date.min), reverse=True)
    else:
        candidates.sort(key=lambda vd: vd[1] or date.min, reverse=True)
    divergence = len(compte) > 1 and champ in ("email", "telephone", "siret", "adresse")
    return candidates[0][0], divergence


_PREFIXES = {"email": "E-mail", "telephone": "Téléphone", "siret": "SIRET", "code_postal": "Code postal"}


def _valide(e: Enregistrement, champ: str) -> bool:
    prefixe = _PREFIXES.get(champ)
    return not prefixe or not any(a.startswith(prefixe) for a in e.anomalies)


def fusionner(groupe: list[Enregistrement], numero: int) -> Client:
    valeurs, divergences = {}, []
    domaines = frozenset(N.cle_comparaison(e.email.split("@")[1]).replace(" ", "")
                         for e in groupe if "@" in e.email)
    for champ in CHAMPS:
        # Une valeur invalide n'est retenue que s'il n'existe aucune valeur valide.
        candidats = [e for e in groupe if getattr(e, champ) and _valide(e, champ)] or groupe
        valeur, diverge = _choisir([(getattr(e, champ), e.date) for e in candidats], champ, domaines)
        valeurs[champ] = valeur
        if diverge:
            autres = sorted({getattr(e, champ) for e in groupe if getattr(e, champ) and getattr(e, champ) != valeur})
            divergences.append(f"{champ} : autre(s) valeur(s) {', '.join(autres)}")

    dates = [e.date for e in groupe if e.date]
    anomalies = sorted({a for e in groupe for a in e.anomalies
                        if not _corrigee_ailleurs(a, valeurs)})
    return Client(
        id=f"CL{numero:05d}",
        valeurs=valeurs,
        premier_contact=min(dates) if dates else None,
        dernier_contact=max(dates) if dates else None,
        sources=[e.source for e in groupe],
        anomalies=anomalies,
        divergences=divergences,
    )


def _corrigee_ailleurs(anomalie: str, valeurs: dict) -> bool:
    """Une anomalie sur une ligne n'en est plus une si la fiche fusionnée a une valeur valide."""
    for prefixe, champ in (("E-mail", "email"), ("Téléphone", "telephone"), ("SIRET", "siret"),
                           ("Code postal", "code_postal")):
        if anomalie.startswith(prefixe):
            valeur_invalide = anomalie.split(" : ", 1)[-1]
            return bool(valeurs.get(champ)) and valeurs[champ] != valeur_invalide.lower().replace(" ", "") \
                and valeurs[champ] != valeur_invalide
    return False
