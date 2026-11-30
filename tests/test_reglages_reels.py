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


# --- Listes d'autorisation contre les identifiants réels de Kodi 21.2 --------------------------


@pytest.fixture(scope="module")
def tous():
    donnees = json.loads((DONNEES / "kodi_tous_reglages.json").read_text(encoding="utf-8"))
    assert donnees["kodi"].startswith("21.")
    return donnees["reglages"]


def test_le_releve_complet_couvre_tout_kodi(tous):
    assert len(tous) > 300  # 312 dans Kodi 21.2 ; un relevé tronqué viderait les tests ci-dessous


def test_chaque_reglage_autorise_existe_dans_kodi_21_2(tous):
    inconnus = sorted(moteur.REGLAGES_AUTORISES - set(tous))
    assert inconnus == [], f"absents de Kodi 21.2 (faute de frappe ?) : {inconnus}"


def test_les_identifiants_autorises_sont_normalises():
    assert all(i == moteur.normaliser(i) for i in moteur.REGLAGES_AUTORISES)


def test_les_reglages_autorises_ne_designent_ni_chemin_ni_extension_sauf_la_langue(tous):
    for identifiant in moteur.REGLAGES_AUTORISES:
        type_ = tous[identifiant]
        assert type_ in ("boolean", "integer", "string", "addon"), (identifiant, type_)
        assert type_ != "addon" or identifiant == "locale.language", identifiant


def test_les_chaines_autorisees_sont_gelees(tous):
    # Une chaîne est le type de réglage le plus dangereux (commande, adresse, identifiant) : toute
    # nouvelle chaîne autorisée doit être relue ici, à la main.
    chaines = sorted(i for i in moteur.REGLAGES_AUTORISES if tous[i] == "string")
    assert chaines == [
        "locale.audiolanguage",
        "locale.country",
        "locale.longdateformat",
        "locale.shortdateformat",
        "locale.speedunit",
        "locale.subtitlelanguage",
        "locale.temperatureunit",
        "locale.timeformat",
        "locale.use24hourclock",
    ]


def test_tout_identifiant_de_kodi_hors_liste_est_refuse(tous):
    refuses = [i for i in tous if moteur.reglage_refuse(i)]
    assert len(refuses) == len(tous) - len(moteur.REGLAGES_AUTORISES)
    assert not set(refuses) & moteur.REGLAGES_AUTORISES


@pytest.mark.parametrize(
    "identifiant",
    sorted(
        json.loads((DONNEES / "kodi_tous_reglages.json").read_text(encoding="utf-8"))["reglages"]
    ),
)
def test_chaque_reglage_de_kodi_absent_de_la_liste_est_refuse(identifiant):
    if identifiant in moteur.REGLAGES_AUTORISES:
        assert not moteur.reglage_refuse(identifiant)
        return
    assert moteur.reglage_refuse(identifiant)
    assert moteur.reglage_refuse(identifiant.upper())  # variante de casse : toujours refusée
    with pytest.raises(moteur.ConfigInvalide, match="non autorisé"):
        moteur.valider({"version": 1, "kodi_majeures": [21], "reglages": {identifiant.title(): 1}})


@pytest.mark.parametrize(
    "identifiant",
    [
        "pvrpowermanagement.setwakeupcmd",
        "pvrparental.pin",
        "gamesachievements.username",
        "gamesachievements.password",
        "services.webserver",
        "addons.unknownsources",
        "network.httpproxyserver",
    ],
)
def test_les_reglages_cites_en_revue_existent_et_sont_refuses(tous, identifiant):
    assert identifiant in tous
    assert moteur.reglage_refuse(identifiant)


def test_les_reglages_d_habillage_autorises_existent_dans_estuary(estuary):
    assert sorted(set(moteur.SKIN_AUTORISES.values()) - set(estuary["booleens"])) == []


def test_les_extensions_autorisees_sont_les_dependances_du_service():
    from xml.etree import ElementTree

    addon = ElementTree.parse(RACINE / "service.kodileap" / "addon.xml").getroot()
    importees = {i.get("addon") for i in addon.findall("requires/import")}
    assert moteur.EXTENSIONS_AUTORISEES <= importees


def test_la_configuration_livree_passe_les_listes_d_autorisation(config):
    assert config["refuses"] == []
    assert [c for c in config["reglages"] if moteur.reglage_refuse(c)] == []
    assert set(config["extensions"]) <= moteur.EXTENSIONS_AUTORISEES


def test_la_configuration_livree_valide_kodi_21(config):
    assert config["kodi_majeures"] == [21]
