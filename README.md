# nettoyage-clients

Un outil Python qui fusionne plusieurs fichiers clients (exports de CRM, fichiers Excel remplis à la main, exports de boutique en ligne…), remet les données au propre et supprime les doublons, même quand le même client a été saisi différemment d'un fichier à l'autre.

![Avant / après sur un client de la démo](docs/avant_apres.png)

## Le problème

Dans beaucoup d'entreprises, les clients sont éparpillés dans plusieurs fichiers qui ne se ressemblent pas : colonnes nommées différemment, « SARL Atelier du Lac » d'un côté et « ATELIER DU LAC » de l'autre, téléphones dans tous les formats, codes postaux auxquels Excel a retiré le 0 initial. Résultat : des doublons, des relances envoyées deux fois, et des chiffres faux dès qu'on compte ses clients.

## Ce que fait l'outil

**Il lit les fichiers tels qu'ils sont.** CSV (séparateur détecté tout seul) ou Excel, avec des noms de colonnes reconnus automatiquement : « Raison sociale », « Société » et « company » désignent le même champ, tout comme « Tél », « Téléphone » et « phone ».

**Il remet chaque donnée au bon format :**
- noms d'entreprise : casse corrigée, forme juridique (SARL, SAS…) extraite où qu'elle soit écrite ;
- contacts : « DUBOIS Léa » et « Léa Dubois » deviennent Léa Dubois ;
- téléphones : `0033612345678`, `+33 6 12…`, `06.12.34…` ou `612345678` (0 perdu par Excel) deviennent `06 12 34 56 78` ;
- e-mails en minuscules et vérifiés, codes postaux à 5 chiffres, SIRET contrôlés (clé de Luhn), dates de tous formats.

**Il retrouve les doublons**, en deux temps :
1. **les correspondances sûres** : même e-mail, même SIRET ou même téléphone ;
2. **les noms d'entreprise très proches dans la même ville** : fautes de frappe, accents, casse, mots inversés ou espaces mal placés.

**Il garde des garde-fous :**
- deux fiches avec des SIRET différents ne sont jamais fusionnées ;
- deux entreprises au nom proche mais avec un contact, un e-mail et un téléphone différents non plus ;
- des homonymes dans des villes différentes restent séparés ;
- une adresse générique (contact@, info@…) n'est pas une preuve qu'il s'agit du même client.

Les cas douteux ne sont pas tranchés au hasard : ils sont listés dans un onglet « À vérifier ».

**Il fusionne chaque groupe en une fiche unique**, en gardant la valeur la plus fréquente et valide, la variante du nom la plus cohérente avec les autres, les dates de premier et de dernier contact, et la liste des lignes d'origine.

## Résultat

Un classeur Excel en quatre onglets :

| Onglet | Contenu |
|---|---|
| Clients | Une ligne par client, propre, avec ses sources et ce qui reste à vérifier |
| Doublons fusionnés | Chaque groupe fusionné, avec les valeurs d'origine ligne par ligne |
| À vérifier | Rapprochements incertains et données invalides restantes |
| Rapport | Lignes lues, clients uniques, doublons, corrections, par fichier |

Et, en option, une base SQLite (tables `clients` et `sources`) pour réimporter les données ailleurs.

## Installation et utilisation

```bash
git clone https://github.com/DrissAC/nettoyage-clients.git
cd nettoyage-clients
pip install -r requirements.txt

python -m nettoyage_clients export_crm.csv salon.xlsx boutique.csv -o clients_propres.xlsx --sqlite clients.db
```

On peut aussi donner un dossier entier : `python -m nettoyage_clients mes_exports/`.

L'option `--seuil` (90 par défaut) règle la similarité des noms à partir de laquelle on fusionne : plus bas, l'outil fusionne plus largement ; plus haut, il est plus prudent.

## Démo et mesure de la qualité

```bash
python scripts/generer_donnees_demo.py
python -m nettoyage_clients donnees_demo -o demo.xlsx
python scripts/evaluer.py
```

Le premier script crée trois exports fictifs (CRM, fichier de salon, boutique en ligne), avec tous les défauts décrits plus haut, des clients présents dans plusieurs fichiers, des homonymes dans d'autres villes, et des contacts qui ont donné leur adresse perso au salon. Il enregistre aussi la vérité terrain, ce qui permet à `evaluer.py` de mesurer la qualité du dédoublonnage :

```
✓ clients_boutique.csv : 187 lignes
✓ contacts_salon_2026.xlsx : 197 lignes
✓ export_crm.csv : 210 lignes

Terminé en 0.6 s
  Lignes lues                                594
  Clients uniques                            372
  Doublons fusionnés                         222
  Clients présents dans plusieurs sources    164
  Téléphones remis au format                 419
  Codes postaux corrigés (0 manquant)        142
  Rapprochements à vérifier                  35
```

Sur ces données, l'outil retrouve les 372 clients réels sans aucune fusion à tort (précision et rappel de 100 %). Ce sont des données générées : sur de vrais fichiers, il faut s'attendre à quelques cas de plus dans l'onglet « À vérifier », et c'est justement son rôle.

Les tests (`pytest`) couvrent la normalisation, les règles de dédoublonnage et l'export.

## Organisation du code

```
nettoyage_clients/
  colonnes.py        reconnaissance des noms de colonnes
  normalisation.py   un nettoyeur par type de donnée
  lecture.py         lecture CSV / Excel et normalisation de chaque ligne
  dedoublonnage.py   correspondances sûres, noms proches, garde-fous
  fusion.py          choix des valeurs pour la fiche unique
  pipeline.py        enchaînement et statistiques
  export.py          classeur Excel et base SQLite
scripts/
  generer_donnees_demo.py
  evaluer.py
tests/
```

## Limites

L'outil compare les entreprises à l'intérieur d'une même ville : deux fiches du même client sans code postal ni ville ne seront rapprochées que par l'e-mail, le SIRET ou le téléphone. Une faute de frappe présente dans toutes les sources d'un client ne peut pas être corrigée. Pour des centaines de milliers de lignes, il faudrait ajouter un découpage plus fin des comparaisons.

---

Projet réalisé par Driss Ait-Chaite, développeur freelance en automatisation et IA. Contact : [Malt](https://www.malt.fr/profile/drissaitchaite) · [LinkedIn](https://www.linkedin.com/in/drissaitchaite)
