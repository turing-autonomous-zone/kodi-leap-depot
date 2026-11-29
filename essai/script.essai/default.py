# SPDX-License-Identifier: GPL-2.0-or-later
"""Banc d'essai uniquement (jamais publié) : exécute la fonction intégrée donnée en argument.

Kodi n'offre pas de JSON-RPC pour les builtins (InstallAddon, ActivateWindow...) ; ce script,
lancé par `Addons.ExecuteAddon`, fait le pont.
"""

import sys

import xbmc

if len(sys.argv) > 1:
    xbmc.executebuiltin(sys.argv[1])
