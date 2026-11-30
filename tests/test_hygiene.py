# SPDX-License-Identifier: GPL-2.0-or-later
"""Dépôt PUBLIC : rien de la maison, licence et compatibilité du code qui tourne dans Kodi."""

from __future__ import annotations

import ast
import re
import subprocess
from pathlib import Path

import pytest

RACINE = Path(__file__).resolve().parent.parent
TEXTES = {".py", ".md", ".xml", ".json", ".yml", ".yaml", ".sh", ".toml", ".html", ".txt", ""}


def fichiers_suivis():
    try:
        sortie = subprocess.run(
            ["git", "-C", str(RACINE), "ls-files", "-z"], capture_output=True, check=True
        ).stdout.decode("utf-8")
        chemins = [RACINE / p for p in sortie.split("\0") if p]
    except (OSError, subprocess.CalledProcessError):
        chemins = [p for p in RACINE.rglob("*") if p.is_file() and ".git" not in p.parts]
    return [p for p in chemins if p.is_file() and p.suffix in TEXTES and p.name != "LICENSE"]


LIENS_AUTORISES = {
    # propriétaire/dépôt GitHub citable ; tout autre lien est refusé, ce qui
    # couvre les dépôts privés de l'organisation sans avoir à les nommer ici.
    "turing-autonomous-zone/kodi-leap-depot",
    "trakt/script.trakt",
    "xbmc/repo-resources",
}
LIEN_GITHUB = re.compile(r"(?:github\.com|raw\.githubusercontent\.com)/([\w.-]+/[\w.-]+)", re.I)
COURRIEL = re.compile(r"[\w.+-]+@(?:[\w-]+\.)+[A-Za-z]{2,}")
INTERDITS = {
    "adresse privée": re.compile(
        r"\b(?:10\.\d{1,3}|192\.168|172\.(?:1[6-9]|2\d|3[01]))\.\d{1,3}\.\d{1,3}\b"
    ),
    "nom de machine local": re.compile(r"\b[\w-]+\.(?:local|lan)\b"),
    "chemin personnel": re.compile(r"/home/\w+|/Users/\w+|C:\\Users\\", re.IGNORECASE),
}


def texte(chemin):
    return chemin.read_text(encoding="utf-8", errors="ignore")


def hors_ce_test():
    return [p for p in fichiers_suivis() if p.name != "test_hygiene.py"]


@pytest.mark.parametrize("nom", sorted(INTERDITS))
def test_rien_de_la_maison_dans_le_depot_public(nom):
    motif = INTERDITS[nom]
    trouves = [str(p.relative_to(RACINE)) for p in hors_ce_test() if motif.search(texte(p))]
    assert trouves == [], f"{nom} dans : {trouves}"


def test_aucun_lien_vers_un_depot_non_autorise():
    trouves = []
    for p in hors_ce_test():
        for depot in LIEN_GITHUB.findall(texte(p)):
            if depot.removesuffix(".git") not in LIENS_AUTORISES:
                trouves.append(f"{p.relative_to(RACINE)} : {depot}")
    assert trouves == [], f"dépôts non autorisés : {trouves}"


def test_aucune_adresse_electronique_hors_noreply():
    trouves = [
        f"{p.relative_to(RACINE)}"
        for p in hors_ce_test()
        for adresse in COURRIEL.findall(texte(p))
        if "noreply" not in adresse.lower()
    ]
    assert trouves == [], f"adresses électroniques dans : {trouves}"


def sources_kodi():
    return sorted(
        list((RACINE / "service.kodileap").rglob("*.py"))
        + list((RACINE / "essai" / "script.essai").rglob("*.py"))
    )


@pytest.mark.parametrize("source", sources_kodi(), ids=lambda p: str(p.relative_to(RACINE)))
def test_code_des_extensions_compatible_python_3_8(source):
    ast.parse(source.read_text(encoding="utf-8"), filename=str(source), feature_version=(3, 8))


def test_pas_d_annotation_moderne_evaluee_a_l_execution():
    # `list[str]` / `X | Y` évalués à l'exécution cassent Python 3.8 ; avec l'import ci-dessous,
    # ils restent du texte.
    for source in (RACINE / "service.kodileap" / "resources" / "lib" / "kodileap").glob("*.py"):
        texte = source.read_text(encoding="utf-8")
        if re.search(r"(?:->|:)\s*(?:list|dict|tuple|set)\[|\w\s\|\s\w", texte.split('"""', 2)[-1]):
            assert "from __future__ import annotations" in texte, source.name


def test_licence_et_en_tetes_spdx():
    assert "GNU GENERAL PUBLIC LICENSE" in (RACINE / "LICENSE").read_text(encoding="utf-8")
    assert "Version 2, June 1991" in (RACINE / "LICENSE").read_text(encoding="utf-8")
    manquants = [
        str(p.relative_to(RACINE))
        for p in fichiers_suivis()
        if p.suffix == ".py"
        and "SPDX-License-Identifier: GPL-2.0-or-later" not in p.read_text(encoding="utf-8")
    ]
    assert manquants == []
    for addon in ("repository.kodileap", "service.kodileap"):
        assert "<license>GPL-2.0-or-later</license>" in (RACINE / addon / "addon.xml").read_text(
            encoding="utf-8"
        )


def test_les_workflows_sont_sobres_et_epingles():
    for workflow in (RACINE / ".github" / "workflows").glob("*.yml"):
        texte = workflow.read_text(encoding="utf-8")
        assert "self-hosted" not in texte and "RUNNER_CI" not in texte, workflow.name
        assert "pull_request_target" not in texte, workflow.name
        assert not re.search(r"--with\s+pytest(?![=\w])", texte), (
            f"{workflow.name} : pytest non épinglé"
        )
        assert not re.search(r"uvx\s+ruff(?!@\d)", texte), f"{workflow.name} : ruff non épinglé"
        for ligne in texte.splitlines():
            if ligne.strip().startswith(("- uses:", "uses:")):
                assert re.search(r"@[0-9a-f]{40}\b", ligne), (
                    f"{workflow.name} : action non épinglée : {ligne}"
                )
        for ligne in texte.splitlines():
            if "runs-on:" in ligne:
                assert ligne.split("runs-on:")[1].strip() == "ubuntu-latest", workflow.name


def test_la_publication_ne_tourne_que_sur_main_et_limite_ses_droits():
    brut = (RACINE / ".github" / "workflows" / "publier.yml").read_text(encoding="utf-8")
    texte = "\n".join(ligne.split("#")[0] for ligne in brut.splitlines())
    assert "pull_request" not in texte
    assert re.search(r"on:\s*\n\s*push:\s*\n\s*branches:\s*\[main\]", texte)
    haut = texte.split("jobs:")[0]
    assert "pages: write" not in haut and "id-token: write" not in haut
    assert texte.count("pages: write") == 1 and texte.count("id-token: write") == 1
