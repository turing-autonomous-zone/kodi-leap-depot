# SPDX-License-Identifier: GPL-2.0-or-later
"""Service Kodi : applique config.json au démarrage si sa version dépasse celle déjà appliquée,
puis règle les sous-titres au démarrage de chaque lecture vidéo.

Aucun réveil périodique : le service dort sur `waitForAbort` ; seul `onAVStarted` le réveille.
"""

import sys
from pathlib import Path

import xbmc
import xbmcaddon
import xbmcgui
import xbmcvfs

sys.path.insert(0, str(Path(__file__).resolve().parent / "resources" / "lib"))

from kodileap import kodi_api, moteur  # noqa: E402

NOM = "service.kodileap"
DELAI_DEMARRAGE = 8  # secondes : laisse l'interface et l'habillage finir de se charger


def journal(texte, niveau=xbmc.LOGINFO):
    xbmc.log("[%s] %s" % (NOM, texte), niveau)


class EcouteurLecture(xbmc.Player):
    """Sous-titres : français seulement si l'audio ne l'est pas. Réagit au démarrage d'une
    lecture, jamais pendant (le choix fait ensuite par l'utilisateur est respecté)."""

    def __init__(self, api):
        xbmc.Player.__init__(self)
        self.api = api

    def onAVStarted(self):  # noqa: N802 (nom imposé par Kodi)
        try:
            resultat = self.api.regler_sous_titres()
        except Exception as erreur:  # un défaut ici ne doit jamais gêner la lecture
            journal("sous-titres : %s : %s" % (erreur.__class__.__name__, erreur), xbmc.LOGWARNING)
            return
        if resultat:
            journal(
                "sous-titres %s (audio %s)"
                % (resultat, "français" if resultat == "coupes" else "autre")
            )


def appliquer_configuration(api, moniteur):
    addon = xbmcaddon.Addon()
    dossier = Path(xbmcvfs.translatePath(addon.getAddonInfo("path")))
    profil = Path(xbmcvfs.translatePath(addon.getAddonInfo("profile")))
    try:
        config = moteur.charger_config(dossier / "resources" / "config.json")
    except moteur.ConfigInvalide as erreur:
        journal("configuration ignorée : %s" % erreur, xbmc.LOGERROR)
        return
    if moniteur.waitForAbort(DELAI_DEMARRAGE):
        return
    resultat = moteur.appliquer(
        config, api, profil / "applique.json", lambda texte: journal(texte, xbmc.LOGWARNING)
    )
    if not resultat["appliquee"]:
        journal("configuration %d déjà appliquée" % resultat["version"])
        return
    if resultat["echecs"]:
        journal(
            "configuration %d appliquée, %d étape(s) à retenter au prochain démarrage"
            % (resultat["version"], len(resultat["echecs"])),
            xbmc.LOGWARNING,
        )
        return
    journal("configuration %d appliquée" % resultat["version"])
    xbmcgui.Dialog().notification(
        "Kodi Leap",
        "Configuration %d appliquée" % resultat["version"],
        xbmcgui.NOTIFICATION_INFO,
        5000,
        False,
    )


def main():
    moniteur = xbmc.Monitor()
    api = kodi_api.ApiKodi(xbmc, moniteur)
    ecouteur = EcouteurLecture(api)  # actif avant la configuration : elle peut durer
    appliquer_configuration(api, moniteur)
    while not moniteur.waitForAbort(3600):
        pass
    del ecouteur


main()
