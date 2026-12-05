"""Export : classeur Excel mis en forme (4 onglets) et, en option, base SQLite."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pandas as pd
from openpyxl import load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from .pipeline import Bilan

ENTETE = PatternFill("solid", fgColor="1F3A5F")
JAUNE = PatternFill("solid", fgColor="FFF2CC")

LIBELLES = {
    "societe": "Société", "forme": "Forme", "siret": "SIRET", "prenom": "Prénom", "nom": "Nom",
    "email": "E-mail", "telephone": "Téléphone", "adresse": "Adresse", "code_postal": "Code postal",
    "ville": "Ville",
}


def table_clients(bilan: Bilan) -> pd.DataFrame:
    lignes = []
    for c in bilan.clients:
        ligne = {"ID": c.id} | {LIBELLES[k]: v for k, v in c.valeurs.items()}
        ligne |= {
            "Premier contact": c.premier_contact,
            "Dernier contact": c.dernier_contact,
            "Nb sources": len(c.sources),
            "Sources": " · ".join(c.sources),
            "À vérifier": " · ".join(c.anomalies + c.divergences),
        }
        lignes.append(ligne)
    return pd.DataFrame(lignes)


def table_doublons(bilan: Bilan) -> pd.DataFrame:
    lignes = []
    for c, groupe in zip(bilan.clients, bilan.groupes):
        if len(groupe) < 2:
            continue
        for e in groupe:
            lignes.append({
                "ID client": c.id, "Fiche retenue": c.valeurs["societe"], "Fichier": e.fichier, "Ligne": e.ligne,
                "Société (d'origine)": e.brut.get("societe", ""), "E-mail (d'origine)": e.brut.get("email", ""),
                "Téléphone (d'origine)": e.brut.get("telephone", ""),
                "Ville (d'origine)": e.brut.get("ville", ""),
            })
    return pd.DataFrame(lignes)


def table_a_verifier(bilan: Bilan) -> pd.DataFrame:
    lignes = [{
        "Type": "Rapprochement incertain", "Détail": p.raison,
        "Enregistrement A": f"{p.a.societe} ({p.a.ville}) — {p.a.source}",
        "Enregistrement B": f"{p.b.societe} ({p.b.ville}) — {p.b.source}",
    } for p in bilan.a_verifier]
    for c in bilan.clients:
        for a in c.anomalies:
            lignes.append({"Type": "Donnée invalide", "Détail": a,
                           "Enregistrement A": f"{c.id} — {c.valeurs['societe']}", "Enregistrement B": ""})
    return pd.DataFrame(lignes, columns=["Type", "Détail", "Enregistrement A", "Enregistrement B"])


def table_rapport(bilan: Bilan) -> pd.DataFrame:
    lignes = [{"Indicateur": k, "Valeur": v} for k, v in bilan.stats.items()]
    lignes.append({"Indicateur": "", "Valeur": None})
    for r in bilan.lectures:
        lignes.append({"Indicateur": f"Fichier {r.fichier}", "Valeur": r.lignes})
        if r.ignorees:
            lignes.append({"Indicateur": f"   colonnes ignorées : {', '.join(r.ignorees)}", "Valeur": None})
    return pd.DataFrame(lignes)


def exporter_excel(bilan: Bilan, chemin: Path) -> None:
    feuilles = {
        "Clients": table_clients(bilan),
        "Doublons fusionnés": table_doublons(bilan),
        "À vérifier": table_a_verifier(bilan),
        "Rapport": table_rapport(bilan),
    }
    with pd.ExcelWriter(chemin, engine="openpyxl") as w:
        for nom, df in feuilles.items():
            df.to_excel(w, sheet_name=nom, index=False)

    wb = load_workbook(chemin)
    for ws in wb.worksheets:
        for cell in ws[1]:
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = ENTETE
            cell.alignment = Alignment(vertical="center")
        ws.freeze_panes = "A2"
        if ws.max_row > 1:
            ws.auto_filter.ref = ws.dimensions
        for i, col in enumerate(ws.columns, start=1):
            largeur = max(len(str(c.value or "")) for c in col)
            ws.column_dimensions[get_column_letter(i)].width = min(max(largeur + 2, 10), 60)

    ws = wb["Clients"]
    entetes = [c.value for c in ws[1]]
    col_verif = entetes.index("À vérifier") + 1
    for row in ws.iter_rows(min_row=2):
        if row[col_verif - 1].value:
            for cell in row:
                cell.fill = JAUNE
        for nom in ("Premier contact", "Dernier contact"):
            row[entetes.index(nom)].number_format = "DD/MM/YYYY"

    # Les doublons d'un même client sont regroupés visuellement (une couleur sur deux).
    ws = wb["Doublons fusionnés"]
    precedent, alterne = None, False
    for row in ws.iter_rows(min_row=2):
        if row[0].value != precedent:
            alterne, precedent = not alterne, row[0].value
        if alterne:
            for cell in row:
                cell.fill = PatternFill("solid", fgColor="EAF1FB")
    wb["Rapport"].column_dimensions["A"].width = 45
    wb.save(chemin)


def exporter_sqlite(bilan: Bilan, chemin: Path) -> None:
    chemin.unlink(missing_ok=True)
    with sqlite3.connect(chemin) as conn:
        clients = table_clients(bilan).drop(columns=["Sources"])
        clients.columns = ["id", "societe", "forme", "siret", "prenom", "nom", "email", "telephone", "adresse",
                           "code_postal", "ville", "premier_contact", "dernier_contact", "nb_sources", "a_verifier"]
        clients.to_sql("clients", conn, index=False)
        sources = pd.DataFrame([
            {"client_id": c.id, "fichier": s.rsplit(":", 1)[0], "ligne": int(s.rsplit(":", 1)[1])}
            for c in bilan.clients for s in c.sources
        ])
        sources.to_sql("sources", conn, index=False)
        conn.execute("CREATE INDEX idx_sources_client ON sources(client_id)")
