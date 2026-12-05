"""Regroupement des enregistrements qui désignent le même client.

1. Correspondances sûres : même e-mail, même SIRET ou même téléphone.
2. Correspondances approximatives : nom d'entreprise très proche (fautes de
   frappe, casse, forme juridique, accents) ET même code postal ou même ville,
   sauf si le contact, l'e-mail et le téléphone se contredisent.
   La comparaison ne se fait qu'entre enregistrements d'un même lieu, ce qui
   évite de fusionner deux homonymes de villes différentes et reste rapide.
3. Garde-fou : deux enregistrements avec des SIRET valides différents ne sont
   jamais fusionnés ; le cas est signalé « à vérifier ».

Les cas limites (nom proche mais sous le seuil) sont aussi remontés pour une
vérification humaine, au lieu d'être fusionnés ou ignorés en silence.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field

from rapidfuzz import fuzz

from .lecture import Enregistrement

SEUIL_FUSION = 90      # score de similarité (0-100) à partir duquel on fusionne
SEUIL_A_VERIFIER = 80  # entre les deux : on signale sans fusionner

# Adresses génériques partagées par plusieurs entreprises : pas une preuve d'identité.
_EMAILS_GENERIQUES = {"contact", "info", "infos", "accueil", "bonjour", "hello", "admin", "compta", "commande"}


@dataclass
class PaireAVerifier:
    a: Enregistrement
    b: Enregistrement
    raison: str


@dataclass
class Resultat:
    groupes: list[list[Enregistrement]]
    a_verifier: list[PaireAVerifier] = field(default_factory=list)


class _Groupes:
    """Union-find : chaque enregistrement pointe vers le représentant de son groupe."""

    def __init__(self, enregistrements):
        self.parent = list(range(len(enregistrements)))
        self.sirets = [{e.siret} if e.siret and not _siret_invalide(e) else set() for e in enregistrements]

    def trouver(self, i):
        while self.parent[i] != i:
            self.parent[i] = self.parent[self.parent[i]]
            i = self.parent[i]
        return i

    def conflit(self, i, j) -> bool:
        a, b = self.sirets[self.trouver(i)], self.sirets[self.trouver(j)]
        return bool(a and b and a != b)

    def unir(self, i, j) -> bool:
        ri, rj = self.trouver(i), self.trouver(j)
        if ri == rj:
            return True
        if self.conflit(i, j):
            return False
        self.parent[rj] = ri
        self.sirets[ri] |= self.sirets[rj]
        return True


def _siret_invalide(e: Enregistrement) -> bool:
    return any(a.startswith("SIRET invalide") for a in e.anomalies)


def _cles_sures(e: Enregistrement):
    if e.email and "@" in e.email and not any(a.startswith("E-mail invalide") for a in e.anomalies):
        if e.email.split("@")[0] not in _EMAILS_GENERIQUES:
            yield "email:" + e.email
    if e.siret and not _siret_invalide(e):
        yield "siret:" + e.siret
    if e.telephone and not any(a.startswith("Téléphone invalide") for a in e.anomalies):
        yield "tel:" + e.telephone


def similarite(a: Enregistrement, b: Enregistrement) -> float:
    """Similarité des noms d'entreprise (0-100), insensible à la casse et aux accents.

    Deux mesures, on garde la meilleure :
    - l'ordre des mots ne compte pas (« Imprimerie du Canal » / « Canal Imprimerie ») ;
    - les espaces ne comptent pas (« Burea uBeauséjour » / « Bureau Beauséjour »).
    """
    if not a.cle_societe or not b.cle_societe:
        return 0.0
    colle_a, colle_b = a.cle_societe.replace(" ", ""), b.cle_societe.replace(" ", "")
    return max(fuzz.token_sort_ratio(a.cle_societe, b.cle_societe), fuzz.ratio(colle_a, colle_b))


def _indices_contraires(a: Enregistrement, b: Enregistrement) -> int:
    """Nombre d'informations qui se contredisent (e-mail, téléphone, nom du contact).

    Même interlocuteur (prénom + nom identiques) : c'est un indice fort du même client,
    on ne compte alors aucune contradiction (il a pu donner un autre e-mail ou numéro).
    """
    if a.nom and b.nom and (a.prenom + a.nom).lower() == (b.prenom + b.nom).lower():
        return 0
    n = 0
    if a.email and b.email and a.email != b.email:
        n += 1
    if a.telephone and b.telephone and a.telephone != b.telephone:
        n += 1
    if a.nom and b.nom and a.nom.lower() != b.nom.lower():
        n += 1
    return n


def dedoublonner(enregistrements: list[Enregistrement], seuil: float = SEUIL_FUSION) -> Resultat:
    g = _Groupes(enregistrements)
    a_verifier: list[PaireAVerifier] = []
    deja_signale = set()

    def signaler(i, j, raison):
        cle = (min(i, j), max(i, j))
        if cle not in deja_signale:
            deja_signale.add(cle)
            a_verifier.append(PaireAVerifier(enregistrements[i], enregistrements[j], raison))

    # 1. Clés sûres
    premier_vu: dict[str, int] = {}
    for i, e in enumerate(enregistrements):
        for cle in _cles_sures(e):
            if cle in premier_vu:
                j = premier_vu[cle]
                if not g.unir(j, i):
                    signaler(j, i, f"Même {cle.split(':')[0]} mais SIRET différents")
            else:
                premier_vu[cle] = i

    # 2. Noms proches dans un même lieu
    par_lieu = defaultdict(list)
    for i, e in enumerate(enregistrements):
        if e.cle_lieu:
            par_lieu[e.cle_lieu].append(i)
    for indices in par_lieu.values():
        for x, i in enumerate(indices):
            for j in indices[x + 1:]:
                if g.trouver(i) == g.trouver(j):
                    continue
                score = similarite(enregistrements[i], enregistrements[j])
                contraires = _indices_contraires(enregistrements[i], enregistrements[j])
                if score >= seuil and contraires >= 2:
                    # Noms proches mais contact, e-mail et téléphone différents : deux entreprises distinctes ?
                    signaler(i, j, f"Noms proches ({score:.0f} %) mais coordonnées différentes")
                elif score >= seuil:
                    if not g.unir(i, j):
                        signaler(i, j, f"Noms très proches ({score:.0f} %) mais SIRET différents")
                elif score >= SEUIL_A_VERIFIER:
                    signaler(i, j, f"Noms proches ({score:.0f} %) dans la même ville")

    groupes = defaultdict(list)
    for i, e in enumerate(enregistrements):
        groupes[g.trouver(i)].append(e)
    # Une paire signalée qui a fini dans le même groupe n'est plus à vérifier.
    a_verifier = [p for p in a_verifier
                  if g.trouver(enregistrements.index(p.a)) != g.trouver(enregistrements.index(p.b))]
    return Resultat(list(groupes.values()), a_verifier)
