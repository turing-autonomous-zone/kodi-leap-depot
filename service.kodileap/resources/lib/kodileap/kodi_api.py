# SPDX-License-Identifier: GPL-2.0-or-later
"""Couche Kodi : JSON-RPC, fonctions intégrées (builtins) et conditions d'affichage (module `xbmc`).

Le module `xbmc` est reçu en paramètre (jamais importé ici) : les tests lui substituent un faux.
"""

from __future__ import annotations

import json

from .moteur import Api, ErreurApi


class ApiKodi(Api):
    def __init__(self, xbmc, moniteur, delai_skin=5):
        self.xbmc = xbmc
        self.moniteur = moniteur
        self.delai_skin = delai_skin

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
