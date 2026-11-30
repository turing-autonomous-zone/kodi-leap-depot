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


def notifier(texte, duree=5000):
    xbmcgui.Dialog().notification("Kodi Leap", texte, xbmcgui.NOTIFICATION_INFO, duree, False)


def charger(dossier):
    try:
        config = moteur.charger_config(dossier / "resources" / "config.json", refuser=False)
    except moteur.ConfigInvalide as erreur:
        journal("configuration ignorée : %s" % erreur, xbmc.LOGERROR)
        return None
    for identifiant in config["refuses"]:
        journal("réglage sensible ignoré (liste de refus) : %s" % identifiant, xbmc.LOGWARNING)
    return config


def version_prise_en_charge(config, api, profil):
    """Garde-fou : la configuration et l'écouteur ne servent que sur une version majeure validée.

    Sur une autre version, rien n'est appliqué ; le refus est journalisé à chaque démarrage et
    notifié une seule fois par version majeure.
    """
    texte = api.version_kodi()
    autorise, majeure = moteur.decider_version(config["kodi_majeures"], texte)
    if autorise:
        return True
    nom = "Kodi %d" % majeure if majeure is not None else "cette version de Kodi"
    journal(
        "%s (%r) n'est pas validée (majeures validées : %s) : rien n'est appliqué"
        % (nom, texte, config["kodi_majeures"]),
        xbmc.LOGWARNING,
    )
    fichier = profil / "version_refusee.json"
    if not moteur.deja_signale(fichier, majeure):
        notifier("%s pas encore pris en charge" % nom, 8000)
        moteur.memoriser_signalement(fichier, majeure)
    return False


def appliquer_configuration(config, api, moniteur, profil):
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
    notifier("Configuration %d appliquée" % resultat["version"])


def main():
    moniteur = xbmc.Monitor()
    api = kodi_api.ApiKodi(xbmc, moniteur)
    addon = xbmcaddon.Addon()
    dossier = Path(xbmcvfs.translatePath(addon.getAddonInfo("path")))
    profil = Path(xbmcvfs.translatePath(addon.getAddonInfo("profile")))
    ecouteurs = []  # l'écouteur doit rester référencé jusqu'à l'arrêt de Kodi
    config = charger(dossier)
    if config is not None and version_prise_en_charge(config, api, profil):
        # Écouteur actif avant la configuration (elle peut durer) ; absent si version non validée.
        ecouteurs.append(EcouteurLecture(api))
        appliquer_configuration(config, api, moniteur, profil)
    while not moniteur.waitForAbort(3600):
        pass
    ecouteurs.clear()


main()
