# SPDX-License-Identifier: GPL-2.0-or-later
"""Service Kodi : applique config.json au démarrage si sa version dépasse celle déjà appliquée.

Rien ne tourne ensuite : le service rend la main dès l'application terminée (aucun réveil).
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


def main():
    addon = xbmcaddon.Addon()
    moniteur = xbmc.Monitor()
    dossier = Path(xbmcvfs.translatePath(addon.getAddonInfo("path")))
    profil = Path(xbmcvfs.translatePath(addon.getAddonInfo("profile")))
    try:
        config = moteur.charger_config(dossier / "resources" / "config.json")
    except moteur.ConfigInvalide as erreur:
        journal("configuration ignorée : %s" % erreur, xbmc.LOGERROR)
        return
    if moniteur.waitForAbort(DELAI_DEMARRAGE):
        return
    api = kodi_api.ApiKodi(xbmc, moniteur)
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


main()
