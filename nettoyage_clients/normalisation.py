"""Normalisation champ par champ.

Chaque fonction renvoie (valeur_propre, anomalie). L'anomalie est un texte court
si la valeur est absente du bon format, None sinon. Une valeur vide n'est pas une anomalie.
"""

from __future__ import annotations

import re
import unicodedata
from datetime import date, datetime

import phonenumbers

FORMES_JURIDIQUES = ["SASU", "SAS", "SARL", "EURL", "SA", "SCI", "SNC", "SELARL", "EI", "EIRL"]
_MOTS_MINUSCULES = {"de", "du", "des", "la", "le", "les", "et", "en", "sur", "sous", "aux", "au", "d", "l"}
_RE_FORME = re.compile(r"[\(\s,-]*\b(" + "|".join(FORMES_JURIDIQUES) + r")\b[\)\s,.]*", re.IGNORECASE)
_RE_EMAIL = re.compile(r"^[a-z0-9._%+\-]+@[a-z0-9.\-]+\.[a-z]{2,}$")


def vide(v) -> bool:
    return v is None or (isinstance(v, float) and v != v) or str(v).strip() in ("", "nan", "None", "NaT")


def texte(v) -> str:
    return "" if vide(v) else re.sub(r"\s+", " ", str(v)).strip()


def sans_accents(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


def cle_comparaison(s: str) -> str:
    """Version « squelette » d'un texte pour comparer : sans accents, casse ni ponctuation."""
    return re.sub(r"[^a-z0-9]+", " ", sans_accents(s).lower()).strip()


def casse_titre(s: str) -> str:
    """« BOULANGERIE DU PORT » → « Boulangerie du Port », « saint-quentin » → « Saint-Quentin »."""
    mots = []
    for i, mot in enumerate(s.split(" ")):
        parties = []
        for k, partie in enumerate(mot.split("-")):
            bas = partie.lower()
            if (i > 0 or k > 0) and bas in _MOTS_MINUSCULES:
                parties.append(bas)
            elif "'" in bas:  # d'artagnan → d'Artagnan
                a, b = bas.split("'", 1)
                parties.append(f"{a}'{b.capitalize()}" if len(a) == 1 else bas.capitalize())
            else:
                parties.append(bas.capitalize())
        mots.append("-".join(parties))
    return " ".join(mots)


def _a_casse_degradee(s: str) -> bool:
    lettres = [c for c in s if c.isalpha()]
    return bool(lettres) and (all(c.isupper() for c in lettres) or all(c.islower() for c in lettres))


# --- Champs ------------------------------------------------------------

def societe(v) -> tuple[str, str, None]:
    """Retourne (nom propre, forme juridique, None). La forme est extraite où qu'elle soit."""
    s = texte(v)
    forme = ""
    m = _RE_FORME.search(s)
    if m:
        forme = m.group(1).upper()
        s = (s[: m.start()] + " " + s[m.end():]).strip(" -,()")
        s = re.sub(r"\s+", " ", s)
    if _a_casse_degradee(s):
        s = casse_titre(s)
    else:  # on respecte la casse d'origine, en corrigeant seulement les petits mots
        s = " ".join(m.lower() if i > 0 and m.lower() in _MOTS_MINUSCULES else m for i, m in enumerate(s.split(" ")))
    return s, forme, None


def personne(v) -> str:
    s = texte(v)
    return casse_titre(s) if s else ""


def separer_contact(v) -> tuple[str, str]:
    """« DUBOIS Léa » ou « Léa Dubois » → (prénom, nom). Un mot tout en majuscules est le nom."""
    mots = texte(v).split(" ")
    if not mots or mots == [""]:
        return "", ""
    majuscules = [m for m in mots if len(m) > 1 and m.isupper()]
    if majuscules and len(majuscules) < len(mots):
        nom = " ".join(majuscules)
        prenom = " ".join(m for m in mots if m not in majuscules)
    else:
        prenom, nom = mots[0], " ".join(mots[1:])
    return personne(prenom), personne(nom)


def email(v) -> tuple[str, str | None]:
    s = texte(v).lower().replace(" ", "")
    if not s:
        return "", None
    if not _RE_EMAIL.match(s):
        return s, f"E-mail invalide : {s}"
    return s, None


def telephone(v) -> tuple[str, str | None]:
    s = texte(v)
    if not s:
        return "", None
    if s.endswith(".0"):  # nombre lu par Excel
        s = s[:-2]
    chiffres = re.sub(r"[^\d+]", "", s)
    if chiffres.startswith("00"):
        chiffres = "+" + chiffres[2:]
    if re.fullmatch(r"[1-9]\d{8}", chiffres):  # le 0 initial a été mangé par Excel
        chiffres = "0" + chiffres
    try:
        numero = phonenumbers.parse(chiffres, "FR")
        if phonenumbers.is_valid_number(numero):
            if numero.country_code == 33:
                return phonenumbers.format_number(numero, phonenumbers.PhoneNumberFormat.NATIONAL), None
            return phonenumbers.format_number(numero, phonenumbers.PhoneNumberFormat.INTERNATIONAL), None
    except phonenumbers.NumberParseException:
        pass
    return s, f"Téléphone invalide : {s}"


def code_postal(v) -> tuple[str, str | None]:
    s = texte(v)
    if s.endswith(".0"):
        s = s[:-2]
    s = re.sub(r"\s", "", s)
    if not s:
        return "", None
    if re.fullmatch(r"\d{4}", s):  # zéro initial perdu par Excel (01000 → 1000)
        s = "0" + s
    if not re.fullmatch(r"\d{5}", s):
        return s, f"Code postal invalide : {s}"
    return s, None


def ville(v) -> str:
    s = texte(v)
    return casse_titre(s) if s and _a_casse_degradee(s) else s


def siret(v) -> tuple[str, str | None]:
    s = re.sub(r"\D", "", texte(v).removesuffix(".0"))
    if not s:
        return "", None
    if len(s) != 14 or not _luhn(s):
        return s, f"SIRET invalide : {s}"
    return s, None


def _luhn(numero: str) -> bool:
    total = 0
    for i, c in enumerate(reversed(numero)):
        n = int(c) * (2 if i % 2 else 1)
        total += n - 9 if n > 9 else n
    return total % 10 == 0


_FORMATS_DATE = ["%d/%m/%Y", "%Y-%m-%d", "%Y-%m-%d %H:%M:%S", "%d-%m-%Y", "%d.%m.%Y", "%d/%m/%y", "%Y/%m/%d"]


def date_(v) -> tuple[date | None, str | None]:
    if vide(v):
        return None, None
    if isinstance(v, datetime):
        return v.date(), None
    if isinstance(v, date):
        return v, None
    s = texte(v)
    for fmt in _FORMATS_DATE:
        try:
            return datetime.strptime(s, fmt).date(), None
        except ValueError:
            continue
    return None, f"Date illisible : {s}"
