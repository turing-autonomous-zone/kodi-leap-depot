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


# --- Liste de refus contre les identifiants réels de Kodi 21.2 ----------------------------------


@pytest.fixture(scope="module")
def tous():
    donnees = json.loads((DONNEES / "kodi_tous_reglages.json").read_text(encoding="utf-8"))
    assert donnees["kodi"].startswith("21.")
    return donnees["reglages"]


def test_la_liste_de_refus_ne_contient_que_des_identifiants_qui_existent(tous):
    inconnus = sorted(moteur.IDENTIFIANTS_REFUSES - set(tous))
    assert inconnus == [], f"absents de Kodi 21.2 (faute de frappe ?) : {inconnus}"


def test_chaque_prefixe_refuse_correspond_a_de_vrais_reglages(tous):
    for prefixe in moteur.PREFIXES_REFUSES:
        assert any(i.startswith(prefixe) for i in tous), f"{prefixe} ne correspond à rien"


@pytest.mark.parametrize(
    "identifiant",
    [
        "services.webserver",
        "services.esenabled",
        "services.upnp",
        "services.airplay",
        "addons.unknownsources",
        "network.usehttpproxy",
        "network.httpproxyserver",
        "masterlock.lockcode",
        "general.addonupdates",
    ],
)
def test_les_reglages_sensibles_cites_par_le_ticket_existent_et_sont_refuses(tous, identifiant):
    assert identifiant in tous
    assert moteur.reglage_refuse(identifiant)


def test_tout_reglage_chemin_ou_extension_est_refuse_sauf_la_langue(tous):
    # Un chemin écrit dans un dossier choisi ; une extension désignée pour s'exécuter.
    oublies = [
        i
        for i, type_ in tous.items()
        if type_ in ("path", "addon") and i != "locale.language" and not moteur.reglage_refuse(i)
    ]
    assert oublies == [], f"à ajouter à la liste de refus : {oublies}"


def test_la_configuration_livree_ne_touche_a_aucun_reglage_refuse(config, tous):
    assert [c for c in config["reglages"] if moteur.reglage_refuse(c)] == []
    assert config["refuses"] == []


def test_la_configuration_livree_valide_kodi_21(config):
    assert config["kodi_majeures"] == [21]
