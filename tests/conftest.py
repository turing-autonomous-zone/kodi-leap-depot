# SPDX-License-Identifier: GPL-2.0-or-later
"""Fausses API Kodi partagées par les tests (aucun vrai Kodi, aucun réseau)."""

from __future__ import annotations

import json

import pytest
from kodileap import moteur
from kodileap.moteur import Api, ErreurApi


class FauxKodi(Api):
    """Faux Kodi au niveau du moteur : mémorise l'état et trace chaque écriture."""

    def __init__(self, reglages=None, extensions=None, skin="skin.estuary"):
        self.reglages = dict(reglages or {})
        self.extensions = dict(extensions or {})  # id -> 'activee' | 'desactivee'
        self.skin = skin
        self.skin_bools = set()
        self.refuses = set()  # réglages que Kodi refuse
        self.ecritures = []

    def reglage_lire(self, identifiant):
        return self.reglages.get(identifiant)

    def reglage_ecrire(self, identifiant, valeur):
        if identifiant in self.refuses:
            raise ErreurApi("%s : valeur refusée" % identifiant)
        self.reglages[identifiant] = valeur
        self.ecritures.append(("reglage", identifiant, valeur))

    def extension_etat(self, identifiant):
        return self.extensions.get(identifiant, "absente")

    def extension_activer(self, identifiant):
        self.extensions[identifiant] = "activee"
        self.ecritures.append(("activer", identifiant, None))

    def skin_courant(self):
        return self.skin

    def skin_lire(self, nom):
        return nom in self.skin_bools

    def skin_ecrire(self, nom, valeur):
        (self.skin_bools.add if valeur else self.skin_bools.discard)(nom)
        self.ecritures.append(("skin", nom, valeur))


@pytest.fixture
def config():
    return moteur.valider(
        {
            "version": 1,
            "kodi_majeures": [21],
            "extensions": ["resource.language.fr_fr", "script.trakt"],
            "reglages": {"locale.language": "resource.language.fr_fr", "filecache.memorysize": 96},
            "accueil": {
                "skin": "skin.estuary",
                "masquer": ["HomeMenuNoMusicButton"],
                "afficher": ["HomeMenuNoMovieButton"],
                "options": {"home_no_categories_widget": True},
            },
        }
    )


@pytest.fixture
def kodi():
    return FauxKodi(extensions={"resource.language.fr_fr": "activee", "script.trakt": "activee"})


class FauxMoniteur:
    """xbmc.Monitor : ne dort jamais ; `avant_attente` permet de simuler l'écoulement du temps."""

    def __init__(self, avant_attente=None, abandon_apres=None):
        self.appels = 0
        self.avant_attente = avant_attente
        self.abandon_apres = abandon_apres

    def waitForAbort(self, secondes):
        self.appels += 1
        if self.avant_attente:
            self.avant_attente(self.appels)
        return self.abandon_apres is not None and self.appels >= self.abandon_apres


class FauxXbmc:
    """Module xbmc : JSON-RPC (réglages, extensions), conditions d'affichage et builtins."""

    def __init__(self, reglages=None, options=None):
        self.reglages = dict(reglages or {})
        self.options = dict(options or {})  # id -> valeurs acceptées (sinon tout est accepté)
        self.addons = {}  # id -> activé ?
        self.skin_bools = set()
        self.builtins = []
        self.ignorer_skin = False
        # Lecteur : une vidéo en cours, audio anglais, une piste de sous-titres française.
        self.joueurs = [{"playerid": 1, "type": "video"}]
        self.audio = {"index": 0, "language": "eng"}
        self.sous_titres = [{"index": 0, "language": "fre", "name": ""}]
        self.sous_titre_actif = False
        self.sous_titre_courant = {"index": 0, "language": "fre"}
        self.appels_lecteur = []

    def executeJSONRPC(self, requete):  # noqa: N802 (nom imposé par Kodi)
        appel = json.loads(requete)
        methode, p = appel["method"], appel["params"]
        if methode == "Settings.GetSettingValue":
            if p["setting"] not in self.reglages:
                return json.dumps({"error": {"message": "Invalid params."}})
            return json.dumps({"result": {"value": self.reglages[p["setting"]]}})
        if methode == "Settings.SetSettingValue":
            if p["setting"] not in self.reglages:
                return json.dumps({"error": {"message": "Invalid params."}})
            acceptees = self.options.get(p["setting"])
            if acceptees is None or p["value"] in acceptees:
                self.reglages[p["setting"]] = p["value"]
            return json.dumps(
                {"result": True}
            )  # comme Kodi 21 : True même si la valeur est ignorée
        if methode == "Player.GetActivePlayers":
            return json.dumps({"result": self.joueurs})
        if methode == "Player.GetProperties":
            return json.dumps(
                {
                    "result": {
                        "currentaudiostream": self.audio,
                        "subtitles": self.sous_titres,
                        "currentsubtitle": self.sous_titre_courant,
                        "subtitleenabled": self.sous_titre_actif,
                    }
                }
            )
        if methode == "Player.SetSubtitle":
            self.appels_lecteur.append(p)
            self.sous_titre_actif = p["subtitle"] != "off"
            if isinstance(p["subtitle"], int):
                self.sous_titre_courant = self.sous_titres[p["subtitle"]]
            return json.dumps({"result": "OK"})
        if methode == "Addons.SetAddonEnabled":
            self.addons[p["addonid"]] = p["enabled"]
            return json.dumps({"result": "OK"})
        return json.dumps({"error": {"message": "Method not found."}})

    def getCondVisibility(self, condition):  # noqa: N802
        nom, _, argument = condition.partition("(")
        argument = argument.rstrip(")")
        if nom == "System.HasAddon":
            return argument in self.addons
        if nom == "System.AddonIsEnabled":
            return self.addons.get(argument, False)
        if nom == "Skin.HasSetting":
            return argument in self.skin_bools
        raise AssertionError("condition inattendue : " + condition)

    def executebuiltin(self, commande, attendre=False):
        self.builtins.append(commande)
        nom, _, argument = commande.partition("(")
        argument = argument.rstrip(")")
        if nom == "Skin.SetBool" and not self.ignorer_skin:
            self.skin_bools.add(argument)
        elif nom == "Skin.Reset" and not self.ignorer_skin:
            self.skin_bools.discard(argument)
