# SPDX-License-Identifier: GPL-2.0-or-later
"""config.json contre ce que déclare un vrai Kodi 21 (relevé par `essai/essai_kodi.py`)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from kodileap import moteur

RACINE = Path(__file__).resolve().parent.parent
DONNEES = Path(__file__).resolve().parent / "donnees"
TYPES_KODI = {
    bool: {"boolean"},
    int: {"integer", "number"},
    str: {"string", "addon", "path"},
    list: {"list"},
}


@pytest.fixture(scope="module")
def config():
    return moteur.charger_config(RACINE / "service.kodileap" / "resources" / "config.json")


@pytest.fixture(scope="module")
def kodi():
    return json.loads((DONNEES / "kodi_reglages.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def estuary():
    return json.loads((DONNEES / "estuary_reglages.json").read_text(encoding="utf-8"))


def test_le_releve_vient_de_kodi_21(kodi, estuary):
    assert kodi["kodi"].startswith("21.")
    assert estuary["kodi"] == kodi["kodi"]


def test_chaque_reglage_existe_dans_kodi_avec_le_bon_type(config, kodi):
    for cle, valeur in config["reglages"].items():
        assert cle in kodi["reglages"], f"{cle} : absent du relevé Kodi 21 (identifiant deviné ?)"
        assert kodi["reglages"][cle]["type"] in TYPES_KODI[type(valeur)], cle


def test_chaque_valeur_est_dans_les_choix_proposes_par_kodi(config, kodi):
    # Kodi 21 répond « vrai » à SetSettingValue même hors des choix : on le contrôle ici.
    for cle, valeur in config["reglages"].items():
        choix = kodi["reglages"][cle]["options"]
        if choix:
            assert valeur in choix, f"{cle} = {valeur!r} hors des choix {choix[:8]}…"


def test_la_langue_passe_avant_la_region(config):
    cles = list(config["reglages"])
    assert cles.index("locale.language") < cles.index("locale.country")


def test_reglages_d_habillage_connus_d_estuary(config, estuary):
    accueil = config["accueil"]
    noms = accueil["masquer"] + accueil["afficher"] + list(accueil["options"])
    inconnus = [n for n in noms if n not in estuary["booleens"]]
    assert inconnus == [], f"absents d'Estuary {estuary['kodi']} : {inconnus}"


def test_les_extensions_de_la_config_sont_des_dependances_du_service(config):
    from xml.etree import ElementTree

    addon = ElementTree.parse(RACINE / "service.kodileap" / "addon.xml").getroot()
    importees = {i.get("addon") for i in addon.findall("requires/import")}
    assert set(config["extensions"]) <= importees
