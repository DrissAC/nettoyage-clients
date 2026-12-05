"""Génère trois exports clients fictifs, comme on en trouve dans une PME :

- export_crm.csv          : export du CRM (séparateur « ; », dates JJ/MM/AAAA)
- contacts_salon_2026.xlsx : fichier Excel rempli à la main pendant un salon
- clients_boutique.csv     : export de la boutique en ligne (séparateur « , »)

Chaque fichier a ses propres noms de colonnes et ses défauts : casse aléatoire,
espaces en trop, téléphones dans tous les formats, codes postaux sans le 0
initial (Excel), e-mails en majuscules ou invalides, raisons sociales écrites
différemment… et surtout des clients présents dans plusieurs fichiers.

La vérité terrain (quel enregistrement correspond à quel client réel) est écrite
dans donnees_demo/verite_terrain.csv pour mesurer la qualité du dédoublonnage.

Toutes les entreprises et personnes sont fictives.

Usage : python scripts/generer_donnees_demo.py
"""

from __future__ import annotations

import csv
import random
import unicodedata
from datetime import date, timedelta
from pathlib import Path

import pandas as pd

SORTIE = Path(__file__).resolve().parent.parent / "donnees_demo"
rng = random.Random(2026)

PRENOMS = ["Camille", "Julien", "Sophie", "Thomas", "Léa", "Nicolas", "Chloé", "Antoine", "Manon", "Hugo",
           "Inès", "Mathieu", "Sarah", "Lucas", "Émilie", "Karim", "Nadia", "Pierre", "Claire", "Yanis",
           "Élodie", "Sébastien", "Aurélie", "Mehdi", "Pauline", "Olivier", "Laura", "Damien", "Céline", "Romain"]
NOMS = ["Martin", "Bernard", "Dubois", "Durand", "Lefebvre", "Moreau", "Laurent", "Simon", "Michel", "Garcia",
        "Roux", "Fontaine", "Chevalier", "Robin", "Gauthier", "Morel", "Benali", "Faure", "Rousseau", "Blanc",
        "Guérin", "Muller", "Henry", "Perrin", "Mercier", "Bonnet", "Lambert", "Girard", "Andrieu", "Lemaire"]
DEBUTS = ["Atelier", "Maison", "Studio", "Cabinet", "Les Jardins", "Boulangerie", "Garage", "Agence", "Imprimerie",
          "Fromagerie", "Menuiserie", "Brasserie", "Pharmacie", "Librairie", "Transports", "Clinique", "Domaine",
          "Ferme", "Cave", "Bureau"]
FINS = ["du Lac", "des Tilleuls", "Saint-Roch", "Lumière", "du Moulin", "Bellevue", "des Remparts", "Horizon",
        "du Port", "Montclair", "des Vignes", "Beauséjour", "du Marché", "Clairval", "des Arts", "Vauban",
        "de la Gare", "Sainte-Anne", "Fontvieille", "du Parc"]
FORMES = ["SARL", "SAS", "SASU", "EURL", "SA", ""]
VILLES = [("75011", "Paris"), ("69003", "Lyon"), ("13006", "Marseille"), ("31000", "Toulouse"), ("33000", "Bordeaux"),
          ("44000", "Nantes"), ("59000", "Lille"), ("67000", "Strasbourg"), ("06000", "Nice"), ("35000", "Rennes"),
          ("01000", "Bourg-en-Bresse"), ("02100", "Saint-Quentin"), ("34000", "Montpellier"), ("21000", "Dijon"),
          ("37000", "Tours"), ("05000", "Gap"), ("74000", "Annecy"), ("29200", "Brest"), ("64100", "Bayonne"),
          ("09100", "Pamiers")]
RUES = ["rue de la République", "avenue Jean Jaurès", "boulevard Victor Hugo", "rue Pasteur", "place du Marché",
        "rue des Écoles", "avenue de la Gare", "rue Nationale", "chemin des Vignes", "rue du Moulin"]
DOMAINES_PERSO = ["gmail.com", "orange.fr", "free.fr", "outlook.fr", "laposte.net"]


def sans_accents(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


def slug(s: str) -> str:
    return "".join(c for c in sans_accents(s).lower() if c.isalnum())


def siret_valide() -> str:
    """Un SIRET au bon format (clé de Luhn correcte) mais tiré au hasard : fictif."""
    while True:
        base = [rng.randint(0, 9) for _ in range(13)]
        for d in range(10):
            num = base + [d]
            total = 0
            for i, c in enumerate(reversed(num)):
                c = c * 2 if i % 2 else c
                total += c - 9 if c > 9 else c
            if total % 10 == 0:
                s = "".join(map(str, num))
                if s[:9] != "000000000":
                    return s


def creer_clients(n: int) -> list[dict]:
    clients, noms_vus = [], set()
    while len(clients) < n:
        nom = f"{rng.choice(DEBUTS)} {rng.choice(FINS)}"
        if nom in noms_vus:
            continue
        noms_vus.add(nom)
        prenom, nom_contact = rng.choice(PRENOMS), rng.choice(NOMS)
        cp, ville = rng.choice(VILLES)
        domaine = slug(nom) + rng.choice([".fr", ".com"])
        clients.append({
            "id": f"C{len(clients) + 1:04d}",
            "societe": nom,
            "forme": rng.choice(FORMES),
            "siret": siret_valide() if rng.random() < 0.7 else "",
            "prenom": prenom,
            "nom": nom_contact,
            "email": (f"{slug(prenom)}.{slug(nom_contact)}@{domaine}" if rng.random() < 0.8
                      else f"{slug(prenom)}{rng.randint(1, 99)}@{rng.choice(DOMAINES_PERSO)}"),
            "tel": f"0{rng.choice([1, 2, 3, 4, 5, 6, 7, 9])}{rng.randint(10_000_000, 99_999_999)}",
            "adresse": f"{rng.randint(1, 120)} {rng.choice(RUES)}",
            "cp": cp,
            "ville": ville,
            "date": date(2023, 1, 1) + timedelta(days=rng.randint(0, 1000)),
        })
    return clients


# --- Défauts réalistes ---------------------------------------------------

def tel_bruite(tel: str) -> str:
    style = rng.randint(0, 5)
    if style == 0:
        return " ".join(tel[i:i + 2] for i in range(0, 10, 2))
    if style == 1:
        return ".".join(tel[i:i + 2] for i in range(0, 10, 2))
    if style == 2:
        return "+33 " + tel[1] + " " + " ".join(tel[i:i + 2] for i in range(2, 10, 2))
    if style == 3:
        return "0033" + tel[1:]
    if style == 4:
        return tel[1:]  # zéro perdu par Excel
    return tel


def societe_bruitee(c: dict) -> str:
    nom = c["societe"]
    forme = c["forme"]
    style = rng.randint(0, 6)
    if style == 0:
        nom = nom.upper()
    elif style == 1:
        nom = nom.lower()
    elif style == 2:
        nom = sans_accents(nom)
    elif style == 3:
        nom = nom.replace(" du ", " Du ").replace(" des ", " Des ")
    elif style == 4:
        nom = "  " + nom + " "
    elif style == 5 and len(nom) > 8:  # faute de frappe
        i = rng.randint(2, len(nom) - 3)
        nom = nom[:i] + nom[i + 1] + nom[i] + nom[i + 2:]
    if forme:
        r = rng.random()
        if r < 0.35:
            nom = f"{nom} {forme}"
        elif r < 0.55:
            nom = f"{forme} {nom}"
        elif r < 0.65:
            nom = f"{nom} ({forme})"
    return nom


def email_bruite(email: str) -> str:
    r = rng.random()
    if r < 0.2:
        return email.upper()
    if r < 0.3:
        return " " + email + " "
    if r < 0.34:
        return email.replace("@", "")  # invalide
    if r < 0.37:
        return email.replace(".fr", ".f")
    return email


def cp_bruite(cp: str) -> str:
    if cp.startswith("0") and rng.random() < 0.7:
        return str(int(cp))  # Excel a mangé le zéro
    return cp


def ville_bruitee(ville: str) -> str:
    return rng.choice([ville, ville.upper(), ville.lower(), sans_accents(ville).upper(), ville.replace("-", " ")])


def peut_etre_vide(valeur, p=0.12):
    return "" if rng.random() < p else valeur


# --- Les trois sources ------------------------------------------------------

def ligne_crm(c):
    return {
        "Raison sociale": societe_bruitee(c),
        "SIRET": peut_etre_vide(c["siret"], 0.1),
        "Contact": f"{c['prenom']} {c['nom']}" if rng.random() < 0.7 else f"{c['nom'].upper()} {c['prenom']}",
        "E-mail": email_bruite(c["email"]),
        "Téléphone": tel_bruite(c["tel"]),
        "Adresse": c["adresse"],
        "CP": cp_bruite(c["cp"]),
        "Ville": ville_bruitee(c["ville"]),
        "Date de création": c["date"].strftime("%d/%m/%Y"),
    }


def ligne_salon(c):
    return {
        "Société": societe_bruitee(c),
        "Prénom": c["prenom"] if rng.random() < 0.9 else c["prenom"].lower(),
        "Nom": c["nom"] if rng.random() < 0.8 else c["nom"].upper(),
        # Au salon, on donne souvent son mail perso et pas toujours son numéro.
        "Mail": (email_bruite(c["email"]) if rng.random() < 0.65
                 else f"{slug(c['prenom'])}.{slug(c['nom'])}{rng.randint(1, 99)}@{rng.choice(DOMAINES_PERSO)}"),
        "Tel": peut_etre_vide(tel_bruite(c["tel"]), 0.35),
        "Code postal": int(c["cp"]),  # stocké en nombre dans Excel : le 0 disparaît
        "Ville": ville_bruitee(c["ville"]),
        "Rencontré le": (c["date"] + timedelta(days=rng.randint(0, 200))).isoformat(),
    }


def ligne_boutique(c):
    return {
        "company": societe_bruitee(c),
        "first_name": c["prenom"],
        "last_name": c["nom"],
        "email": email_bruite(c["email"]).lower(),
        "phone": tel_bruite(c["tel"]),
        "address": peut_etre_vide(c["adresse"]),
        "zip": cp_bruite(c["cp"]),
        "city": ville_bruitee(c["ville"]),
        "created_at": (c["date"] + timedelta(days=rng.randint(0, 400))).strftime("%Y-%m-%d %H:%M:%S"),
    }


def main() -> None:
    SORTIE.mkdir(exist_ok=True)
    clients = creer_clients(360)
    sources = {"export_crm.csv": ([], ligne_crm), "contacts_salon_2026.xlsx": ([], ligne_salon),
               "clients_boutique.csv": ([], ligne_boutique)}
    verite = []

    for c in clients:
        # Chaque client est dans 1 à 3 sources, parfois en double dans la même.
        presences = [s for s in sources if rng.random() < 0.45] or [rng.choice(list(sources))]
        if rng.random() < 0.06:
            presences.append(presences[0])
        for s in presences:
            lignes, fabrique = sources[s]
            lignes.append(fabrique(c))
            verite.append({"fichier": s, "ligne": len(lignes) + 1, "client_reel": c["id"]})

    # Homonymes : même nom d'entreprise dans une autre ville, mais client différent.
    for c in rng.sample(clients, 12):
        autre = dict(c, id=f"H{c['id'][1:]}", siret=siret_valide(), prenom=rng.choice(PRENOMS),
                     nom=rng.choice(NOMS), tel=f"0{rng.randint(1, 5)}{rng.randint(10_000_000, 99_999_999)}")
        autre["cp"], autre["ville"] = rng.choice([v for v in VILLES if v[1] != c["ville"]])
        autre["email"] = f"contact@{slug(autre['societe'])}-{slug(autre['ville'])}.fr"
        lignes, fabrique = sources["export_crm.csv"]
        lignes.append(fabrique(autre))
        verite.append({"fichier": "export_crm.csv", "ligne": len(lignes) + 1, "client_reel": autre["id"]})

    for nom, (lignes, _) in sources.items():
        # On mélange l'ordre des lignes en gardant la vérité terrain alignée.
        ordre = list(range(len(lignes)))
        rng.shuffle(ordre)
        lignes_melangees = [lignes[i] for i in ordre]
        nouvelle_position = {ancienne: nouvelle for nouvelle, ancienne in enumerate(ordre)}
        for v in verite:
            if v["fichier"] == nom:
                v["ligne"] = nouvelle_position[v["ligne"] - 2] + 2
        df = pd.DataFrame(lignes_melangees)
        chemin = SORTIE / nom
        if nom.endswith(".xlsx"):
            df.to_excel(chemin, index=False)
        elif nom == "export_crm.csv":
            df.to_csv(chemin, index=False, sep=";", encoding="utf-8-sig")
        else:
            df.to_csv(chemin, index=False, encoding="utf-8")
        print(f"✓ {nom} : {len(df)} lignes")

    with open(SORTIE / "verite_terrain.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["fichier", "ligne", "client_reel"])
        w.writeheader()
        w.writerows(sorted(verite, key=lambda v: (v["fichier"], v["ligne"])))
    reels = len({v["client_reel"] for v in verite})
    print(f"\n{len(verite)} lignes au total pour {reels} clients réels")


if __name__ == "__main__":
    main()
