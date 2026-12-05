from pathlib import Path

import pandas as pd
import pytest

from nettoyage_clients import normalisation as N
from nettoyage_clients.colonnes import reconnaitre_colonnes
from nettoyage_clients.dedoublonnage import dedoublonner
from nettoyage_clients.export import exporter_excel, exporter_sqlite
from nettoyage_clients.fusion import fusionner
from nettoyage_clients.lecture import Enregistrement
from nettoyage_clients.pipeline import traiter


# --- Normalisation -------------------------------------------------------

@pytest.mark.parametrize("brut, attendu", [
    ("06 12 34 56 78", "06 12 34 56 78"),
    ("06.12.34.56.78", "06 12 34 56 78"),
    ("+33 6 12 34 56 78", "06 12 34 56 78"),
    ("0033612345678", "06 12 34 56 78"),
    ("612345678", "06 12 34 56 78"),        # 0 perdu par Excel
    ("612345678.0", "06 12 34 56 78"),
])
def test_telephone(brut, attendu):
    assert N.telephone(brut) == (attendu, None)


def test_telephone_invalide():
    valeur, anomalie = N.telephone("12 34")
    assert anomalie and "invalide" in anomalie


@pytest.mark.parametrize("brut, attendu", [("6000", "06000"), ("75011", "75011"), ("1000.0", "01000")])
def test_code_postal(brut, attendu):
    assert N.code_postal(brut) == (attendu, None)


def test_email():
    assert N.email("  Lea.Dubois@Exemple.FR ") == ("lea.dubois@exemple.fr", None)
    assert N.email("lea.duboisexemple.fr")[1].startswith("E-mail invalide")
    assert N.email("lea@exemple.f")[1].startswith("E-mail invalide")


@pytest.mark.parametrize("brut, nom, forme", [
    ("SARL   Boulangerie du Port", "Boulangerie du Port", "SARL"),
    ("BOULANGERIE DU PORT (SAS)", "Boulangerie du Port", "SAS"),
    ("Boulangerie Du Port EURL", "Boulangerie du Port", "EURL"),
    ("boulangerie du port", "Boulangerie du Port", ""),
])
def test_societe(brut, nom, forme):
    assert N.societe(brut)[:2] == (nom, forme)


def test_separer_contact():
    assert N.separer_contact("DUBOIS Léa") == ("Léa", "Dubois")
    assert N.separer_contact("Léa Dubois") == ("Léa", "Dubois")


def test_siret():
    assert N.siret("960 308 246 28194") == ("96030824628194", None)
    assert N.siret("96030824628195")[1].startswith("SIRET invalide")


def test_dates():
    assert str(N.date_("03/10/2026")[0]) == "2026-10-03"
    assert str(N.date_("2026-10-03 14:00:00")[0]) == "2026-10-03"


def test_colonnes():
    corresp, inconnues = reconnaitre_colonnes(["Raison sociale", "E-mail", "Tél", "CP", "Commentaire"])
    assert corresp == {"Raison sociale": "societe", "E-mail": "email", "Tél": "telephone", "CP": "code_postal"}
    assert inconnues == ["Commentaire"]


# --- Dédoublonnage -------------------------------------------------------

def rec(source, **kw):
    fichier, ligne = source.split(":")
    e = Enregistrement(fichier=fichier, ligne=int(ligne), **kw)
    return e


def test_meme_email_fusionne():
    a = rec("a.csv:2", societe="Atelier du Lac", email="lea@atelierdulac.fr")
    b = rec("b.csv:2", societe="ATELIER LAC", email="lea@atelierdulac.fr")
    assert len(dedoublonner([a, b]).groupes) == 1


def test_faute_de_frappe_meme_ville_fusionne():
    a = rec("a.csv:2", societe="Bureau Beauséjour", code_postal="44000")
    b = rec("b.csv:2", societe="Burea uBeausejour", code_postal="44000")
    assert len(dedoublonner([a, b]).groupes) == 1


def test_homonymes_villes_differentes_non_fusionnes():
    a = rec("a.csv:2", societe="Garage du Port", code_postal="44000")
    b = rec("b.csv:2", societe="Garage du Port", code_postal="13006")
    assert len(dedoublonner([a, b]).groupes) == 2


def test_siret_differents_jamais_fusionnes():
    a = rec("a.csv:2", societe="Garage du Port", code_postal="44000", siret="96030824628194")
    b = rec("b.csv:2", societe="Garage du Port", code_postal="44000", siret="57551313735379")
    r = dedoublonner([a, b])
    assert len(r.groupes) == 2 and len(r.a_verifier) == 1


def test_noms_proches_coordonnees_differentes_signales():
    a = rec("a.csv:2", societe="Fromagerie du Parc", code_postal="13006", nom="Laurent",
            email="c.laurent@parc.fr", telephone="05 53 95 18 61")
    b = rec("b.csv:2", societe="Fromagerie du Lac", code_postal="13006", nom="Bernard",
            email="m.bernard@lac.fr", telephone="06 46 26 56 38")
    r = dedoublonner([a, b])
    assert len(r.groupes) == 2


def test_email_generique_ne_suffit_pas():
    a = rec("a.csv:2", societe="Cave du Lac", email="contact@groupe.fr", code_postal="44000")
    b = rec("b.csv:2", societe="Garage Vauban", email="contact@groupe.fr", code_postal="69003")
    assert len(dedoublonner([a, b]).groupes) == 2


def test_fusion_prefere_valeur_valide_et_frequente():
    a = rec("a.csv:2", societe="Atelier du Lac", email="lea@lac.fr", ville="LYON")
    b = rec("b.csv:2", societe="Atelier du Lac", email="lealac.fr", ville="Lyon",
            anomalies=["E-mail invalide : lealac.fr"])
    c = rec("c.csv:2", societe="Atelier du Lac", email="lea@lac.fr", ville="Lyon")
    client = fusionner([a, b, c], 1)
    assert client.valeurs["email"] == "lea@lac.fr"
    assert client.anomalies == []
    assert len(client.sources) == 3


# --- De bout en bout -----------------------------------------------------

def test_bout_en_bout(tmp_path):
    (tmp_path / "crm.csv").write_text(
        "Raison sociale;E-mail;Téléphone;CP;Ville\n"
        "SARL Atelier du Lac;LEA@ATELIERDULAC.FR;06.12.34.56.78;6000;NICE\n"
        "Garage Vauban;contact@vauban.fr;0491000000;13006;Marseille\n", encoding="utf-8")
    pd.DataFrame([{"company": "atelier du lac", "email": "lea@atelierdulac.fr", "zip": "06000", "city": "Nice"}]
                 ).to_excel(tmp_path / "boutique.xlsx", index=False)
    bilan = traiter([tmp_path / "crm.csv", tmp_path / "boutique.xlsx"])
    assert bilan.stats["Clients uniques"] == 2
    assert bilan.stats["Doublons fusionnés"] == 1
    lac = next(c for c in bilan.clients if "Lac" in c.valeurs["societe"])
    assert lac.valeurs["code_postal"] == "06000" and lac.valeurs["telephone"] == "06 12 34 56 78"

    exporter_excel(bilan, tmp_path / "sortie.xlsx")
    exporter_sqlite(bilan, tmp_path / "sortie.db")
    feuilles = pd.read_excel(tmp_path / "sortie.xlsx", sheet_name=None)
    assert list(feuilles) == ["Clients", "Doublons fusionnés", "À vérifier", "Rapport"]
    assert len(feuilles["Clients"]) == 2
    assert Path(tmp_path / "sortie.db").exists()
