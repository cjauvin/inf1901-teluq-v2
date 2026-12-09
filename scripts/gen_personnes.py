# /// script
# requires-python = ">=3.10"
# ///
"""Génère content/docs/610-personnes.md, l'index des personnes mentionnées dans le cours.

La liste des personnes est tenue à la main dans scripts/data/personnes.txt (format décrit
en tête de ce fichier). Le script parcourt les pages de content/docs, repère chaque
mention, et la rattache à la section ## où elle se trouve (ou au début de la page). Les
crédits photo, les shortcodes d'image, les blocs de code et les commentaires HTML ne
sont pas lus.

À relancer après tout ajout de prose : uv run scripts/gen_personnes.py
Les personnes sans aucune mention sont signalées, pas inscrites."""
import re
import subprocess
import unicodedata
from collections import defaultdict
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
DOCS = RACINE / "content" / "docs"
DONNEES = RACINE / "scripts" / "data" / "personnes.txt"
SORTIE = DOCS / "610-personnes.md"
EXCLUES = {"17-journal.md", "610-personnes.md"}
ESP = r"[ \u00a0\u202f\n]+"
LETTRE = r"[\wÀ-ÿ-]"


def sans_accents(s):
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


def motif(forme):
    """Une forme de nom, espaces souples, bornée par des non-lettres."""
    parties = [re.escape(p) for p in forme.split()]
    return re.compile(rf"(?<!{LETTRE}){ESP.join(parties)}(?!{LETTRE})")


def lire_personnes():
    personnes = []
    for ligne in DONNEES.read_text().splitlines():
        ligne = ligne.strip()
        if not ligne or ligne.startswith("#"):
            continue
        champs = [c.strip() for c in ligne.split("|")]
        nom = champs[0]
        if "," in nom:
            famille, prenom = [x.strip() for x in nom.split(",", 1)]
            complets, seul = [f"{prenom} {famille}"], famille
        else:
            famille, prenom = nom, ""
            complets, seul = [nom], None
        portee, exclusions = "page", []
        for opt in champs[1:]:
            if opt == "*":
                portee = "partout"
            elif opt == "-":
                seul = None
            elif opt.startswith("="):
                complets.append(opt[1:])
            elif opt.startswith("~"):
                seul = opt[1:]
            elif opt.startswith("!"):
                exclusions.append(re.compile(opt[1:], re.I))
        personnes.append({
            "affichage": nom, "cle": sans_accents(nom).lower().replace("'", ""),
            "complets": [motif(f) for f in complets],
            "seul": motif(seul) if seul and seul not in complets else None,
            "portee": portee, "exclusions": exclusions,
        })
    return personnes


def ancre(titre):
    """L'identifiant que Hugo donne à un titre (l'espace insécable disparaît)."""
    t = re.sub(r"[*_`]", "", titre)
    t = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", t).lower()
    t = "".join(c for c in t if c.isalnum() or c in " -_")
    return t.replace(" ", "-")


def nettoyer(texte):
    """Retire ce qui n'est pas de la prose : code, commentaires, images, crédits."""
    texte = re.sub(r"```.*?```", lambda m: "\n" * m.group().count("\n"), texte, flags=re.S)
    texte = re.sub(r"<!--.*?-->", lambda m: "\n" * m.group().count("\n"), texte, flags=re.S)
    texte = re.sub(r"\{\{<\s*image.*?>\}\}", "", texte, flags=re.S)
    # Dans une légende, garder la description (les personnes sur la photo), pas le crédit.
    texte = re.sub(r'<p class="image-credit">(.*?)</p>',
                   lambda m: re.split(r"\b(?:Photos?|Images?|Source)\s*(?:&nbsp;|\s)*:", m.group(1))[0],
                   texte, flags=re.S)
    texte = re.sub(r"\]\([^)]*\)", "]", texte)
    return texte


def lire_pages():
    pages = []
    for f in sorted(DOCS.rglob("*.md")):
        if f.name in EXCLUES or f.name == "_index.md" and f.parent == DOCS:
            continue
        brut = f.read_text()
        m = re.match(r"---\n(.*?)\n---\n", brut, re.S)
        if not m:
            continue
        entete = m.group(1)
        if re.search(r"render:\s*never", entete):
            continue
        titre = re.search(r'^title:\s*"?(.*?)"?\s*$', entete, re.M).group(1)
        poids = int((re.search(r"^weight:\s*(\d+)", entete, re.M) or [0, 0])[1])
        rel = f.relative_to(RACINE / "content").with_suffix("").as_posix()
        if f.name == "_index.md":
            rel = f.parent.relative_to(RACINE / "content").as_posix()
        module = f.parent.name if f.parent.name.startswith("module") else ""
        # Découpage en sections ## (le texte avant le premier ## mène à la page).
        corps = nettoyer(brut[m.end():])
        sections, courant, vus = [], ("", ""), defaultdict(int)
        tampon = []
        for ligne in corps.splitlines():
            h = re.match(r"^## (.+?)\s*$", ligne)
            if h:
                sections.append((courant, "\n".join(tampon)))
                a = ancre(h.group(1))
                n = vus[a]
                vus[a] += 1
                courant, tampon = (h.group(1).replace(" ", " "), a if n == 0 else f"{a}-{n}"), []
            else:
                tampon.append(ligne)
        sections.append((courant, "\n".join(tampon)))
        pages.append({"titre": titre, "rel": rel, "module": module, "poids": poids,
                      "ordre_module": module or "module0", "sections": sections, "texte": corps})
    pages.sort(key=lambda p: (p["ordre_module"], p["poids"]))
    return pages


def mentions(personne, texte, autorise_seul):
    for rx in personne["complets"] + ([personne["seul"]] if autorise_seul and personne["seul"] else []):
        for m in rx.finditer(texte):
            if any(e.search(texte, max(0, m.start() - 40), m.end() + 40) and
                   any(x.start() <= m.start() and m.end() <= x.end()
                       for x in e.finditer(texte, max(0, m.start() - 40), m.end() + 40))
                   for e in personne["exclusions"]):
                continue
            return True
    return False


def main():
    personnes, pages = lire_personnes(), lire_pages()
    index, absentes = {}, []
    for p in personnes:
        trouve = []
        for page in pages:
            complet_ici = any(rx.search(page["texte"]) for rx in p["complets"])
            seul_ok = p["portee"] == "partout" or complet_ici
            secs = [(t, a) for (t, a), txt in page["sections"] if mentions(p, txt, seul_ok)]
            if secs:
                trouve.append((page, secs))
        if trouve:
            index[p["cle"]] = (p, trouve)
        else:
            absentes.append(p["affichage"])

    lignes = ["---", 'title: "Personnes mentionnées"', "weight: 610", "slug: personnes", "---", "",
              "<!-- Page générée par scripts/gen_personnes.py à partir de scripts/data/personnes.txt :",
              "     ne pas la modifier à la main. -->", "", "# Personnes mentionnées", "",
              "Cette page recense les personnes nommées dans le cours, par ordre alphabétique. Pour",
              "chacune, les liens mènent aux pages, et aux sections de ces pages, où elle est",
              f"mentionnée. Elle compte {len(index)} personnes.", ""]
    lettre = None
    for cle in sorted(index):
        p, trouve = index[cle]
        initiale = sans_accents(p["affichage"])[0].upper()
        if initiale != lettre:
            lettre = initiale
            lignes += [f"## {lettre}", ""]
        morceaux = []
        for page, secs in trouve:
            prefixe = f"M{page['module'][-1]} · " if page["module"] else ""
            lien = f"{prefixe}[{page['titre']}]({page['rel']})"
            sous = [f"[{t}]({page['rel']}/#{a})" for t, a in secs if a]
            morceaux.append(lien + (f" ({', '.join(sous)})" if sous else ""))
        lignes.append(f"- **{p['affichage']}** : " + " ; ".join(morceaux))
    lignes.append("")
    SORTIE.write_text("\n".join(lignes))
    subprocess.run(["uv", "run", str(RACINE / "scripts" / "espaces_insecables.py"), str(SORTIE)],
                   check=True, capture_output=True)
    print(f"{SORTIE.name} écrit : {len(index)} personnes")
    if absentes:
        print("Sans mention :", ", ".join(absentes))


if __name__ == "__main__":
    main()
