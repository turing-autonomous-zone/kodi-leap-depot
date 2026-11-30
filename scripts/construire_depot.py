#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Construit le dépôt Kodi publié par GitHub Pages (addons.xml, .md5, zips, manifeste, index).

Usage :
  uv run --no-project --python 3.12 scripts/construire_depot.py [--sortie site]
                                                                [--publie URL_OU_CHEMIN]
                                                                [--url-base URL]

- `--publie` : manifeste.json déjà publié (URL ou fichier). Une extension ne peut ni reculer de
  version ni changer de contenu sans changer de version (Kodi ne la mettrait jamais à jour).
  Absent ou introuvable
  (premier déploiement) : contrôle ignoré.
- `--url-base` : remplace l'adresse de publication de repository.kodileap (essais locaux).
L'identité d'une extension est l'`empreinte` de son contenu décompressé (noms et octets triés,
après remplacements), jamais le hash du zip : le niveau de compression dépend de la zlib de
l'interpréteur et ne doit pas faire croire à un changement.
Bibliothèque standard uniquement ; Windows et Linux.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import urllib.error
import urllib.request
import zipfile
from pathlib import Path
from xml.etree import ElementTree

RACINE = Path(__file__).resolve().parent.parent
EXTENSIONS = ("repository.kodileap", "service.kodileap")
URL_PAR_DEFAUT = "https://turing-autonomous-zone.github.io/kodi-leap-depot/"
DATE_FIXE = (2020, 1, 1, 0, 0, 0)
IGNORES = {"__pycache__", ".pytest_cache", ".ruff_cache"}
MOTIF_VERSION = re.compile(r"^\d+\.\d+\.\d+$")

sys.path.insert(0, str(RACINE / "service.kodileap" / "resources" / "lib"))


class ErreurConstruction(Exception):
    pass


def version_tuple(version: str) -> tuple[int, ...]:
    if not MOTIF_VERSION.match(version):
        raise ErreurConstruction(f"version invalide {version!r} (forme attendue : 1.2.3)")
    return tuple(int(p) for p in version.split("."))


def lire_addon(dossier: Path) -> tuple[str, str, str]:
    """(id, version, texte du addon.xml sans déclaration XML)."""
    chemin = dossier / "addon.xml"
    try:
        texte = chemin.read_text(encoding="utf-8")
        racine = ElementTree.fromstring(texte.encode("utf-8"))
    except (OSError, ElementTree.ParseError) as erreur:
        raise ErreurConstruction(f"{chemin} illisible : {erreur.__class__.__name__}") from None
    identifiant, version = racine.get("id"), racine.get("version")
    if racine.tag != "addon" or not identifiant or not version:
        raise ErreurConstruction(f"{chemin} : élément <addon id= version=> attendu")
    if identifiant != dossier.name:
        raise ErreurConstruction(f"{chemin} : id {identifiant} différent du dossier {dossier.name}")
    version_tuple(version)
    corps = re.sub(r"^\s*<\?xml[^>]*\?>\s*", "", texte)
    return identifiant, version, corps.strip()


def fichiers_a_zipper(dossier: Path) -> list[Path]:
    trouves = []
    for chemin in sorted(dossier.rglob("*")):
        relatif = chemin.relative_to(dossier)
        if chemin.is_symlink():
            # Un lien pourrait faire entrer dans le zip un fichier hors du dépôt (secret du runner).
            raise ErreurConstruction(f"lien symbolique interdit dans une extension : {relatif}")
        if (
            not chemin.is_file()
            or IGNORES & set(relatif.parts)
            or chemin.suffix in (".pyc", ".pyo")
        ):
            continue
        if any(partie.startswith(".") for partie in relatif.parts):
            raise ErreurConstruction(f"fichier caché interdit dans une extension : {relatif}")
        trouves.append(chemin)
    return trouves


def empreinte(entrees: dict[str, bytes]) -> str:
    """Empreinte d'un contenu : sha256 des (nom, sha256 des octets) triés par nom."""
    resume = hashlib.sha256()
    for nom in sorted(entrees):
        resume.update(f"{nom}\0{hashlib.sha256(entrees[nom]).hexdigest()}\n".encode())
    return resume.hexdigest()


def empreinte_zip(archive: Path) -> str:
    """Empreinte du contenu décompressé d'un zip (indépendante de la compression)."""
    with zipfile.ZipFile(archive) as zf:
        return empreinte({n: zf.read(n) for n in zf.namelist() if not n.endswith("/")})


def zipper(
    dossier: Path,
    destination: Path,
    remplacements: dict[str, str] | None = None,
    niveau: int = 9,
) -> str:
    """Zip de `dossier` (racine = nom du dossier, dates et droits fixes) ; renvoie l'empreinte."""
    destination.parent.mkdir(parents=True, exist_ok=True)
    entrees = {}
    for chemin in fichiers_a_zipper(dossier):
        donnees = chemin.read_bytes()
        if remplacements and chemin.name == "addon.xml":
            texte = donnees.decode("utf-8")
            for ancien, nouveau in remplacements.items():
                texte = texte.replace(ancien, nouveau)
            donnees = texte.encode("utf-8")
        entrees[f"{dossier.name}/{chemin.relative_to(dossier).as_posix()}"] = donnees
    with zipfile.ZipFile(destination, "w", zipfile.ZIP_DEFLATED, compresslevel=niveau) as zf:
        for nom in sorted(entrees):
            info = zipfile.ZipInfo(nom, DATE_FIXE)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            zf.writestr(info, entrees[nom], compresslevel=niveau)
    return empreinte(entrees)


def page_index(titre: str, liens: list[tuple[str, str]]) -> str:
    lignes = [f'    <li><a href="{href}">{texte}</a></li>' for href, texte in liens]
    return (
        '<!doctype html>\n<html lang="fr">\n<head>\n<meta charset="utf-8">\n'
        f"<title>{titre}</title>\n</head>\n<body>\n<h1>{titre}</h1>\n<ul>\n"
        + "\n".join(lignes)
        + "\n</ul>\n</body>\n</html>\n"
    )


def construire(racine: Path, sortie: Path, url_base: str | None = None) -> dict:
    """Écrit le dépôt dans `sortie` et renvoie le manifeste {id: {version, empreinte}}."""
    from kodileap import moteur  # validation de config.json avant toute publication

    try:
        moteur.charger_config(racine / "service.kodileap" / "resources" / "config.json")
    except moteur.ConfigInvalide as erreur:
        raise ErreurConstruction(f"config.json invalide : {erreur}") from None
    remplacements = {URL_PAR_DEFAUT: url_base.rstrip("/") + "/"} if url_base else None
    sortie.mkdir(parents=True, exist_ok=True)
    manifeste, morceaux, liens_racine = {}, [], []
    for identifiant in EXTENSIONS:
        dossier = racine / identifiant
        ident, version, corps = lire_addon(dossier)
        if remplacements:
            for ancien, nouveau in remplacements.items():
                corps = corps.replace(ancien, nouveau)
        nom_zip = f"{ident}-{version}.zip"
        signature = zipper(dossier, sortie / ident / nom_zip, remplacements)
        manifeste[ident] = {"version": version, "empreinte": signature}
        morceaux.append(corps)
        (sortie / ident / "index.html").write_text(
            page_index(ident, [(nom_zip, nom_zip)]), encoding="utf-8"
        )
        liens_racine.append((f"{ident}/", f"{ident}/"))
    addons = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<addons>\n'
    addons += "\n".join(morceaux) + "\n</addons>\n"
    ElementTree.fromstring(addons.encode("utf-8"))  # doit rester un XML valide
    (sortie / "addons.xml").write_text(addons, encoding="utf-8", newline="\n")
    (sortie / "addons.xml.md5").write_text(
        hashlib.md5(addons.encode("utf-8")).hexdigest(), encoding="ascii"
    )
    (sortie / "manifeste.json").write_text(
        json.dumps(manifeste, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    liens_racine += [("addons.xml", "addons.xml"), ("addons.xml.md5", "addons.xml.md5")]
    (sortie / "index.html").write_text(
        page_index("Dépôt Kodi Leap", liens_racine), encoding="utf-8"
    )
    (sortie / ".nojekyll").write_text("", encoding="utf-8")
    return manifeste


def comparer_au_publie(nouveau: dict, publie: dict) -> list[str]:
    """Erreurs si une extension recule, ou change de contenu sans changer de version."""
    erreurs = []
    for identifiant, courant in nouveau.items():
        ancien = publie.get(identifiant)
        if not ancien:
            continue
        a, n = version_tuple(ancien["version"]), version_tuple(courant["version"])
        if n < a:
            erreurs.append(
                f"{identifiant} : version {courant['version']} < publiée {ancien['version']}"
            )
        elif n == a and courant["empreinte"] != ancien["empreinte"]:
            erreurs.append(
                f"{identifiant} : contenu modifié sans changer de version ({courant['version']}) : "
                "incrémente la version dans addon.xml, sinon Kodi ne la mettra jamais à jour"
            )
    return erreurs


def lire_publie(source: str | None) -> dict | None:
    """Manifeste déjà publié ; None s'il n'y en a pas encore (premier déploiement)."""
    if not source:
        return None
    try:
        if re.match(r"^https?://", source):
            with urllib.request.urlopen(source, timeout=20) as reponse:  # noqa: S310
                return json.loads(reponse.read().decode("utf-8"))
        return json.loads(Path(source).read_text(encoding="utf-8"))
    except urllib.error.HTTPError as erreur:
        if erreur.code == 404:
            return None
        raise ErreurConstruction(f"manifeste publié : HTTP {erreur.code}") from None
    except FileNotFoundError:
        return None
    except (OSError, ValueError) as erreur:
        raise ErreurConstruction(
            f"manifeste publié illisible : {erreur.__class__.__name__}"
        ) from None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--sortie", default="site", type=Path)
    parser.add_argument("--publie", help="manifeste.json déjà publié (URL ou chemin)")
    parser.add_argument("--url-base", help="adresse de publication de remplacement (essais locaux)")
    args = parser.parse_args(argv)
    try:
        manifeste = construire(RACINE, args.sortie, args.url_base)
        publie = lire_publie(args.publie)
        erreurs = comparer_au_publie(manifeste, publie) if publie else []
    except ErreurConstruction as erreur:
        print(f"ERREUR : {erreur}", file=sys.stderr)
        return 1
    for erreur in erreurs:
        print(f"ERREUR : {erreur}", file=sys.stderr)
    if erreurs:
        return 1
    for identifiant, infos in manifeste.items():
        print(f"{identifiant} {infos['version']} empreinte {infos['empreinte'][:12]}")
    print(f"dépôt construit dans {args.sortie}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
