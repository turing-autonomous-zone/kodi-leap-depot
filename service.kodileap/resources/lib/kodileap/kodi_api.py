# SPDX-License-Identifier: GPL-2.0-or-later
"""Couche Kodi : JSON-RPC, fonctions intégrées (builtins) et conditions d'affichage (module `xbmc`).

Le module `xbmc` est reçu en paramètre (jamais importé ici) : les tests lui substituent un faux.
"""

from __future__ import annotations

import json

from .moteur import Api, ErreurApi, decider_sous_titres


class ApiKodi(Api):
    def __init__(self, xbmc, moniteur, delai_skin=5):
        self.xbmc = xbmc
        self.moniteur = moniteur
        self.delai_skin = delai_skin

    def version_kodi(self):
        """Texte de `System.BuildVersion` (ex. '21.2 (21.2.0) Git:...')."""
        return self.xbmc.getInfoLabel("System.BuildVersion")

    # --- JSON-RPC ---------------------------------------------------------------------------------

    def appel(self, methode, parametres=None):
        requete = {"jsonrpc": "2.0", "id": 1, "method": methode, "params": parametres or {}}
        reponse = json.loads(self.xbmc.executeJSONRPC(json.dumps(requete)))
        if "error" in reponse:
            raise ErreurApi("%s refusé : %s" % (methode, reponse["error"].get("message", "?")))
        return reponse.get("result")

    # --- Réglages ---------------------------------------------------------------------------------

    def reglage_lire(self, identifiant):
        return self.appel("Settings.GetSettingValue", {"setting": identifiant})["value"]

    def reglage_ecrire(self, identifiant, valeur):
        if (
            self.appel("Settings.SetSettingValue", {"setting": identifiant, "value": valeur})
            is not True
        ):
            raise ErreurApi("%s : valeur %r refusée" % (identifiant, valeur))
        # Kodi répond True même pour une valeur absente des options : on relit.
        relue = self.reglage_lire(identifiant)
        if relue != valeur:
            raise ErreurApi("%s : valeur %r non retenue (relu %r)" % (identifiant, valeur, relue))

    # --- Extensions -------------------------------------------------------------------------------

    def extension_etat(self, identifiant):
        if not self.xbmc.getCondVisibility("System.HasAddon(%s)" % identifiant):
            return "absente"
        if self.xbmc.getCondVisibility("System.AddonIsEnabled(%s)" % identifiant):
            return "activee"
        return "desactivee"

    def extension_activer(self, identifiant):
        self.appel("Addons.SetAddonEnabled", {"addonid": identifiant, "enabled": True})

    # --- Sous-titres ------------------------------------------------------------------------------

    def regler_sous_titres(self):
        """À appeler au démarrage d'une lecture vidéo : applique `decider_sous_titres`.

        Renvoie 'coupes', 'actives' ou None (rien fait). Ne touche à rien hors vidéo.
        """
        joueurs = [j for j in self.appel("Player.GetActivePlayers") if j.get("type") == "video"]
        if not joueurs:
            return None
        identifiant = joueurs[0]["playerid"]
        etat = self.appel(
            "Player.GetProperties",
            {
                "playerid": identifiant,
                "properties": [
                    "currentaudiostream",
                    "subtitles",
                    "currentsubtitle",
                    "subtitleenabled",
                ],
            },
        )
        decision = decider_sous_titres(
            (etat.get("currentaudiostream") or {}).get("language"), etat.get("subtitles") or []
        )
        if decision is None:
            return None
        action, index = decision
        if action == "couper":
            if not etat.get("subtitleenabled"):
                return None
            self.appel("Player.SetSubtitle", {"playerid": identifiant, "subtitle": "off"})
            return "coupes"
        courante = (etat.get("currentsubtitle") or {}).get("index")
        if etat.get("subtitleenabled") and courante == index:
            return None
        self.appel(
            "Player.SetSubtitle", {"playerid": identifiant, "subtitle": index, "enable": True}
        )
        return "actives"

    # --- Habillage --------------------------------------------------------------------------------

    def skin_courant(self):
        return self.reglage_lire("lookandfeel.skin")

    def skin_lire(self, nom):
        return bool(self.xbmc.getCondVisibility("Skin.HasSetting(%s)" % nom))

    def skin_ecrire(self, nom, valeur):
        commande = "Skin.SetBool(%s)" if valeur else "Skin.Reset(%s)"
        self.xbmc.executebuiltin(commande % nom, True)
        ecoule = 0.0
        while self.skin_lire(nom) != valeur:
            if ecoule >= self.delai_skin or self.moniteur.waitForAbort(0.25):
                raise ErreurApi("réglage d'habillage %s non pris en compte" % nom)
            ecoule += 0.25
