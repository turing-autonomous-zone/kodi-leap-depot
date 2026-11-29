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


INTERDITS = {
    "adresse privée": re.compile(
        r"\b(?:10\.\d{1,3}|192\.168|172\.(?:1[6-9]|2\d|3[01]))\.\d{1,3}\.\d{1,3}\b"
    ),
    "nom de machine local": re.compile(r"\b[\w-]+\.(?:local|lan)\b"),
    "dépôt privé de l'organisation": re.compile(
        r"turing-autonomous-zone/(?!kodi-leap-depot\b)[\w.-]+", re.IGNORECASE
    ),
    "chemin personnel": re.compile(r"/home/(?!k\b)\w+|C:\\Users\\", re.IGNORECASE),
    "compte nominatif": re.compile(r"alchaumet", re.IGNORECASE),
}


@pytest.mark.parametrize("nom", sorted(INTERDITS))
def test_rien_de_la_maison_dans_le_depot_public(nom):
    motif = INTERDITS[nom]
    trouves = [
        str(p.relative_to(RACINE))
        for p in fichiers_suivis()
        if p.name != "test_hygiene.py"
        and motif.search(p.read_text(encoding="utf-8", errors="ignore"))
    ]
    assert trouves == [], f"{nom} dans : {trouves}"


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
