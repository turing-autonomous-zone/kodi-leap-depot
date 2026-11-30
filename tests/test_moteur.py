# SPDX-License-Identifier: GPL-2.0-or-later
"""Logique de service.kodileap contre une fausse API Kodi : idempotence, reprise, validation."""

from __future__ import annotations

import copy
import json

import pytest
from conftest import FauxKodi
from kodileap import moteur
from kodileap.moteur import ConfigInvalide, appliquer, lire_etat, plan, valider


def test_applique_tout_dans_l_ordre(config, kodi, tmp_path):
    resultat = appliquer(config, kodi, tmp_path / "applique.json")
    assert resultat == {"appliquee": True, "echecs": [], "version": 1}
    genres = [e[0] for e in kodi.ecritures]
    # Extensions vérifiées d'abord (la langue avant les réglages qui en dépendent), puis réglages,
    # puis habillage.
    assert genres == ["reglage", "reglage", "skin", "skin"]
    assert kodi.reglages == {
        "locale.language": "resource.language.fr_fr",
        "filecache.memorysize": 96,
    }
    assert kodi.skin_bools == {"HomeMenuNoMusicButton", "home_no_categories_widget"}
    assert lire_etat(tmp_path / "applique.json") == {"version": 1, "restant": []}


def test_deuxieme_passage_ne_fait_rien(config, kodi, tmp_path):
    appliquer(config, kodi, tmp_path / "e.json")
    kodi.ecritures.clear()
    resultat = appliquer(config, kodi, tmp_path / "e.json")
    assert resultat["appliquee"] is False
    assert kodi.ecritures == []


def test_idempotente_meme_sans_memoire_de_version(config, kodi, tmp_path):
    appliquer(config, kodi, tmp_path / "a.json")
    kodi.ecritures.clear()
    appliquer(
        config, kodi, tmp_path / "autre.json"
    )  # état perdu : on réexamine, sans rien réécrire
    assert kodi.ecritures == []


def test_version_superieure_reapplique_seulement_les_differences(config, kodi, tmp_path):
    appliquer(config, kodi, tmp_path / "e.json")
    kodi.ecritures.clear()
    kodi.reglages["filecache.memorysize"] = (
        64  # changé à la main, puis la config passe en version 2
    )
    config = copy.deepcopy(config)
    config["version"] = 2
    appliquer(config, kodi, tmp_path / "e.json")
    assert kodi.ecritures == [("reglage", "filecache.memorysize", 96)]
    assert lire_etat(tmp_path / "e.json")["version"] == 2


def test_version_inferieure_ou_egale_n_ecrase_pas_un_choix_manuel(config, kodi, tmp_path):
    appliquer(config, kodi, tmp_path / "e.json")
    kodi.reglages["filecache.memorysize"] = 64
    kodi.ecritures.clear()
    config["version"] = 1
    assert appliquer(config, kodi, tmp_path / "e.json")["appliquee"] is False
    anterieure = copy.deepcopy(config)
    ecrire = moteur.ecrire_etat
    ecrire(tmp_path / "futur.json", 5, [])
    assert appliquer(anterieure, kodi, tmp_path / "futur.json")["appliquee"] is False
    assert kodi.reglages["filecache.memorysize"] == 64


def test_extension_absente_est_retentee_seule(config, tmp_path):
    # Trakt n'est pas encore là (le réseau manquait à l'installation de ses dépendances par Kodi).
    kodi = FauxKodi(extensions={"resource.language.fr_fr": "activee"})
    journal = []
    resultat = appliquer(config, kodi, tmp_path / "e.json", journal.append)
    assert resultat["echecs"] == ["extension:script.trakt"]
    assert any("script.trakt" in ligne and "absente" in ligne for ligne in journal)
    assert lire_etat(tmp_path / "e.json") == {"version": 1, "restant": ["extension:script.trakt"]}
    # Kodi installe Trakt ; entre-temps un réglage a été changé à la main : il reste tel quel.
    kodi.reglages["filecache.memorysize"] = 64
    kodi.extensions["script.trakt"] = "activee"
    kodi.ecritures.clear()
    resultat = appliquer(config, kodi, tmp_path / "e.json")
    assert resultat == {"appliquee": True, "echecs": [], "version": 1}
    assert kodi.ecritures == []
    assert kodi.reglages["filecache.memorysize"] == 64


def test_reglage_refuse_est_a_retenter_sans_bloquer_les_suivants(config, kodi, tmp_path):
    kodi.refuses.add("locale.language")
    resultat = appliquer(config, kodi, tmp_path / "e.json")
    assert resultat["echecs"] == ["reglage:locale.language"]
    assert kodi.reglages["filecache.memorysize"] == 96
    assert "HomeMenuNoMusicButton" in kodi.skin_bools


def test_extension_desactivee_est_activee(config, kodi, tmp_path):
    kodi.extensions["script.trakt"] = "desactivee"
    appliquer(config, kodi, tmp_path / "e.json")
    assert ("activer", "script.trakt", None) in kodi.ecritures
    assert kodi.extensions["script.trakt"] == "activee"


def test_autre_habillage_n_est_pas_touche(config, tmp_path):
    kodi = FauxKodi(
        skin="skin.autre",
        extensions={"resource.language.fr_fr": "activee", "script.trakt": "activee"},
    )
    journal = []
    resultat = appliquer(config, kodi, tmp_path / "e.json", journal.append)
    assert resultat["echecs"] == []
    assert kodi.skin_bools == set()
    assert any("skin.autre" in ligne for ligne in journal)


def test_une_exception_inattendue_ne_fait_pas_tomber_le_service(config, kodi, tmp_path):
    def casse(identifiant):
        raise RuntimeError("boum")

    kodi.reglage_lire = casse
    resultat = appliquer(config, kodi, tmp_path / "e.json")
    assert resultat["echecs"] == ["reglage:locale.language", "reglage:filecache.memorysize"]
    assert "HomeMenuNoMusicButton" in kodi.skin_bools


@pytest.mark.parametrize(
    "contenu", ["", "pas du json", "[]", '{"version": "x"}', '{"restant": []}']
)
def test_etat_abime_vaut_rien_d_applique(tmp_path, contenu):
    chemin = tmp_path / "e.json"
    chemin.write_text(contenu, encoding="utf-8")
    assert lire_etat(chemin) == {"version": 0, "restant": []}
    assert lire_etat(tmp_path / "absent.json") == {"version": 0, "restant": []}


def test_ecriture_d_etat_cree_le_dossier_et_ne_laisse_pas_de_temporaire(tmp_path):
    chemin = tmp_path / "profil" / "applique.json"
    moteur.ecrire_etat(chemin, 3, ["reglage:x.y"])
    assert json.loads(chemin.read_text(encoding="utf-8")) == {
        "version": 3,
        "restant": ["reglage:x.y"],
    }
    assert [p.name for p in chemin.parent.iterdir()] == ["applique.json"]


BASE = {"version": 1, "kodi_majeures": [21], "extensions": [], "reglages": {}, "accueil": {}}


@pytest.mark.parametrize(
    ("modif", "message"),
    [
        ({"version": 0}, "version"),
        ({"version": True}, "version"),
        ({"version": "1"}, "version"),
        ({"inconnue": 1}, "inconnues"),
        ({"extensions": "script.trakt"}, "extensions"),
        ({"extensions": [""]}, "extensions"),
        ({"reglages": []}, "reglages"),
        ({"reglages": {"sansPoint": 1}}, "identifiant"),
        ({"reglages": {"a.b": 1.5}}, "a.b"),
        ({"reglages": {"a.b": None}}, "a.b"),
        ({"accueil": {"masquer": "x"}}, "masquer"),
        ({"accueil": {"nimporte": 1}}, "inconnues"),
        ({"accueil": {"masquer": ["X"], "afficher": ["X"]}}, "à la fois"),
        ({"accueil": {"options": {"x": 1}}}, "options"),
        ({"accueil": {"skin": ""}}, "skin"),
    ],
)
def test_validation_refuse_les_configurations_mal_formees(modif, message):
    config = dict(BASE, **modif)
    with pytest.raises(ConfigInvalide, match=message):
        valider(config)


def test_validation_refuse_ce_qui_n_est_pas_un_objet():
    with pytest.raises(ConfigInvalide):
        valider([])


def test_config_livree_est_valide_et_ne_masque_pas_ce_qu_elle_affiche():
    from pathlib import Path

    chemin = (
        Path(__file__).resolve().parent.parent / "service.kodileap" / "resources" / "config.json"
    )
    config = moteur.charger_config(chemin)
    assert config["version"] >= 1
    assert plan(config)
    assert moteur.charger_config(chemin) == config


def test_charger_config_signale_un_fichier_illisible(tmp_path):
    with pytest.raises(ConfigInvalide, match="illisible"):
        moteur.charger_config(tmp_path / "absent.json")
    (tmp_path / "c.json").write_text("{", encoding="utf-8")
    with pytest.raises(ConfigInvalide, match="illisible"):
        moteur.charger_config(tmp_path / "c.json")


# --- Sous-titres : « seulement si l'audio n'est pas en français » -------------------------------

FR = {"index": 2, "language": "fre"}
EN = {"index": 1, "language": "eng"}


@pytest.mark.parametrize(
    "langue", ["fre", "fra", "fr", "FRE", "Fra", "FR", "fr-FR", "fr_CA", " fre "]
)
def test_audio_francais_coupe_les_sous_titres(langue):
    assert moteur.decider_sous_titres(langue, [EN, FR]) == ("couper", None)
    assert moteur.decider_sous_titres(langue, []) == ("couper", None)


@pytest.mark.parametrize("langue", ["eng", "jpn", "und", "", None, "fro", "frisian"])
def test_audio_etranger_active_la_premiere_piste_francaise(langue):
    assert moteur.decider_sous_titres(langue, [EN, FR, {"index": 3, "language": "FRA"}]) == (
        "activer",
        2,
    )


def test_audio_etranger_sans_sous_titre_francais_ne_fait_rien():
    assert moteur.decider_sous_titres("eng", [EN]) is None
    assert moteur.decider_sous_titres("eng", []) is None
    assert moteur.decider_sous_titres("eng", [{"index": 0}]) is None


# --- Version de Kodi ----------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("texte", "majeure"),
    [
        ("21.2 (21.2.0) Git:20250330-nogitfound", 21),
        ("21.0 (21.0.0) Git:abc", 21),
        ("22.0-ALPHA1 (22.0.0) Git:20260101-abc", 22),
        ("23.0-ALPHA1 (22.90.701) Git:xyz", 23),
        ("  v21.1", 21),
        ("21", 21),
        ("21-rc2", 21),
        ("", None),
        (None, None),
        ("inconnue", None),
        ("Kodi 21.2", None),
        (".21", None),
    ],
)
def test_majeure_kodi_lue_de_facon_robuste(texte, majeure):
    assert moteur.majeure_kodi(texte) == majeure


def test_decider_version():
    assert moteur.decider_version([21], "21.2 (21.2.0) Git:abc") == (True, 21)
    assert moteur.decider_version([21, 22], "22.0-ALPHA1 (22.0.0)") == (True, 22)
    assert moteur.decider_version([21], "22.0-ALPHA1 (22.0.0)") == (False, 22)
    assert moteur.decider_version([21], "illisible") == (False, None)
    assert moteur.decider_version([21], "") == (False, None)


def test_signalement_memorise_par_majeure(tmp_path):
    fichier = tmp_path / "profil" / "version_refusee.json"
    assert moteur.deja_signale(fichier, 22) is False
    moteur.memoriser_signalement(fichier, 22)
    assert moteur.deja_signale(fichier, 22) is True
    assert moteur.deja_signale(fichier, 23) is False
    fichier.write_text("{abîmé", encoding="utf-8")
    assert moteur.deja_signale(fichier, 22) is False


@pytest.mark.parametrize("valeur", [None, [], "21", [0], [True], [21.5], ["21"]])
def test_kodi_majeures_obligatoire_et_bien_forme(valeur):
    config = dict(BASE, kodi_majeures=valeur)
    with pytest.raises(ConfigInvalide, match="kodi_majeures"):
        valider(config)
    sans = {k: v for k, v in BASE.items() if k != "kodi_majeures"}
    with pytest.raises(ConfigInvalide, match="kodi_majeures"):
        valider(sans)


# --- Liste de refus (réglages sensibles) --------------------------------------------------------


@pytest.mark.parametrize(
    "identifiant",
    [
        "services.webserver",
        "services.esenabled",
        "services.esallinterfaces",
        "addons.unknownsources",
        "addons.updatemode",
        "network.usehttpproxy",
        "network.httpproxyserver",
        "smb.workgroup",
        "nfs.version",
        "masterlock.lockcode",
        "general.addonupdates",
        "debug.screenshotpath",
        "powermanagement.shutdownstate",
        "input.enablemouse",
        "lookandfeel.skin",
        "screensaver.mode",
        "weather.addon",
        "subtitles.custompath",
        "videolibrary.moviesetsfolder",
    ],
)
def test_reglage_sensible_refuse_a_la_construction(identifiant):
    config = dict(BASE, reglages={identifiant: True})
    with pytest.raises(ConfigInvalide, match="réglage sensible refusé"):
        valider(config)


def test_reglage_sensible_retire_et_liste_sur_un_boitier():
    config = dict(BASE, reglages={"filecache.memorysize": 96, "services.webserver": True})
    sortie = valider(config, refuser=False)
    assert sortie["reglages"] == {"filecache.memorysize": 96}
    assert sortie["refuses"] == ["services.webserver"]
    assert valider(dict(BASE), refuser=False)["refuses"] == []


@pytest.mark.parametrize(
    "identifiant",
    ["locale.language", "locale.country", "filecache.buffermode", "myvideos.extractthumb"],
)
def test_reglages_ordinaires_restent_permis(identifiant):
    assert valider(dict(BASE, reglages={identifiant: 1}))["refuses"] == []


def test_charger_config_applique_la_liste_de_refus(tmp_path):
    chemin = tmp_path / "c.json"
    contenu = dict(BASE, reglages={"network.usehttpproxy": True})
    chemin.write_text(json.dumps(contenu), encoding="utf-8")
    with pytest.raises(ConfigInvalide, match="réglage sensible"):
        moteur.charger_config(chemin)
    assert moteur.charger_config(chemin, refuser=False)["refuses"] == ["network.usehttpproxy"]
