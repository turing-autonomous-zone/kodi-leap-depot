# SPDX-License-Identifier: GPL-2.0-or-later
"""Couche xbmc de service.kodileap contre un faux module xbmc (aucun vrai Kodi)."""

from __future__ import annotations

import tempfile
from pathlib import Path

import pytest
from conftest import FauxMoniteur, FauxXbmc
from kodileap.kodi_api import ApiKodi
from kodileap.moteur import ErreurApi, appliquer, valider


def api(xbmc, moniteur=None, **options):
    return ApiKodi(xbmc, moniteur or FauxMoniteur(), **options)


def test_reglage_lire_et_ecrire():
    xbmc = FauxXbmc({"filecache.memorysize": 20})
    kodi = api(xbmc)
    assert kodi.reglage_lire("filecache.memorysize") == 20
    kodi.reglage_ecrire("filecache.memorysize", 96)
    assert xbmc.reglages["filecache.memorysize"] == 96


def test_reglage_inconnu_est_une_erreur_claire():
    with pytest.raises(ErreurApi, match="Settings.GetSettingValue refusé"):
        api(FauxXbmc()).reglage_lire("nope.nope")


def test_valeur_ignoree_par_kodi_est_detectee_a_la_relecture():
    # Kodi 21 répond True à SetSettingValue même pour une valeur hors options : on relit.
    xbmc = FauxXbmc({"locale.country": "Belgique"}, options={"locale.country": ["Belgique"]})
    with pytest.raises(ErreurApi, match="non retenue"):
        api(xbmc).reglage_ecrire("locale.country", "France")


def test_etats_d_une_extension():
    xbmc = FauxXbmc()
    kodi = api(xbmc)
    assert kodi.extension_etat("script.trakt") == "absente"
    xbmc.addons["script.trakt"] = False
    assert kodi.extension_etat("script.trakt") == "desactivee"
    kodi.extension_activer("script.trakt")
    assert kodi.extension_etat("script.trakt") == "activee"


def test_le_service_ne_lance_jamais_installaddon():
    # Kodi 21 pose une question à l'écran (« Extension requise ») à chaque InstallAddon : interdit.
    xbmc = FauxXbmc()
    config = valider({"version": 1, "kodi_majeures": [21], "extensions": ["script.trakt"]})
    resultat = appliquer(config, api(xbmc), Path(tempfile.mkdtemp()) / "e.json")
    assert resultat["echecs"] == ["extension:script.trakt"]
    assert xbmc.builtins == []


def test_reglage_d_habillage_pose_puis_retire():
    xbmc = FauxXbmc()
    kodi = api(xbmc)
    kodi.skin_ecrire("HomeMenuNoMusicButton", True)
    assert kodi.skin_lire("HomeMenuNoMusicButton") is True
    kodi.skin_ecrire("HomeMenuNoMusicButton", False)
    assert kodi.skin_lire("HomeMenuNoMusicButton") is False
    assert xbmc.builtins == [
        "Skin.SetBool(HomeMenuNoMusicButton)",
        "Skin.Reset(HomeMenuNoMusicButton)",
    ]


def test_reglage_d_habillage_non_pris_en_compte_expire():
    xbmc = FauxXbmc()
    xbmc.ignorer_skin = True
    with pytest.raises(ErreurApi, match="non pris en compte"):
        api(xbmc, delai_skin=1).skin_ecrire("HomeMenuNoMusicButton", True)


def test_de_bout_en_bout_moteur_et_couche_kodi(tmp_path):
    xbmc = FauxXbmc(
        {
            "lookandfeel.skin": "skin.estuary",
            "locale.language": "resource.language.en_gb",
            "filecache.memorysize": 20,
        }
    )
    config = valider(
        {
            "version": 1,
            "kodi_majeures": [21],
            "extensions": [],
            "reglages": {"locale.language": "resource.language.fr_fr", "filecache.memorysize": 96},
            "accueil": {"skin": "skin.estuary", "masquer": ["HomeMenuNoMusicButton"]},
        }
    )
    resultat = appliquer(config, api(xbmc), tmp_path / "applique.json")
    assert resultat["echecs"] == []
    assert xbmc.reglages["locale.language"] == "resource.language.fr_fr"
    assert xbmc.skin_bools == {"HomeMenuNoMusicButton"}
    xbmc.builtins.clear()
    assert appliquer(config, api(xbmc), tmp_path / "applique.json")["appliquee"] is False
    assert xbmc.builtins == []


# --- Sous-titres au démarrage d'une lecture -----------------------------------------------------


def test_vo_active_les_sous_titres_francais():
    xbmc = FauxXbmc()
    assert api(xbmc).regler_sous_titres() == "actives"
    assert xbmc.appels_lecteur == [{"playerid": 1, "subtitle": 0, "enable": True}]
    assert xbmc.sous_titre_actif is True


def test_audio_francais_coupe_les_sous_titres_que_kodi_avait_actives():
    xbmc = FauxXbmc()
    xbmc.audio = {"index": 0, "language": "fre"}
    xbmc.sous_titre_actif = True
    assert api(xbmc).regler_sous_titres() == "coupes"
    assert xbmc.appels_lecteur == [{"playerid": 1, "subtitle": "off"}]


def test_audio_francais_sans_sous_titres_actifs_ne_touche_a_rien():
    xbmc = FauxXbmc()
    xbmc.audio = {"index": 0, "language": "fra"}
    assert api(xbmc).regler_sous_titres() is None
    assert xbmc.appels_lecteur == []


def test_deja_en_place_ne_touche_a_rien():
    xbmc = FauxXbmc()
    xbmc.sous_titre_actif = True  # piste française déjà choisie par Kodi
    assert api(xbmc).regler_sous_titres() is None
    assert xbmc.appels_lecteur == []


def test_vo_sans_piste_francaise_ne_touche_a_rien():
    xbmc = FauxXbmc()
    xbmc.sous_titres = [{"index": 0, "language": "eng"}]
    assert api(xbmc).regler_sous_titres() is None
    assert xbmc.appels_lecteur == []


def test_pas_de_lecture_video_ne_touche_a_rien():
    for joueurs in ([], [{"playerid": 0, "type": "audio"}]):
        xbmc = FauxXbmc()
        xbmc.joueurs = joueurs
        assert api(xbmc).regler_sous_titres() is None
        assert xbmc.appels_lecteur == []
