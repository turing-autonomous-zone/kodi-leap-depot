# Évaluation : script.trakt (Enigma, 2026-11-30)

**Verdict : OK sous conditions**, pour la version **3.9.0**, commit `67eb035269f8a6cc81a5c2382f19f6a22c354fa5`
(tag `v3.9.0` de `trakt/script.trakt`, relevé avec `git ls-remote`).

## Ce que c'est

Extension du dépôt officiel de Kodi (« scrobbler » Trakt.tv), éditeur Trakt.tv. Elle est déclarée comme
**dépendance** de `service.kodileap` : Kodi l'installe et la met à jour depuis le dépôt officiel de Kodi, pas depuis
ce dépôt.

## Ce qu'elle exécute et envoie

- Un service (`default.py`) et un script. Lu dans le code de 3.9.0 : aucun `eval`, `exec`, `subprocess` ni
  `os.system` ; un seul domaine appelé, `https://api.trakt.tv` (bibliothèque standard `urllib`, proxy facultatif
  réglé dans l'extension).
- Elle envoie à Trakt, pour le compte de l'utilisateur : l'**historique de visionnage** (scrobble en temps réel :
  titre, identifiants IMDb/TMDb/TVDb, progression), l'état vu/non vu de la médiathèque, la **collection** (liste
  des films et épisodes présents dans la médiathèque Kodi) et les notes, selon ses réglages. Rien n'est envoyé
  tant que le compte n'est pas autorisé (code d'activation saisi sur le site de Trakt).
- La visibilité de l'historique (public, privé) se règle sur le compte Trakt, pas dans l'extension.

## Jeton

Autorisation par code d'appareil. Les jetons d'accès et de renouvellement sont stockés **en clair** dans les
réglages de l'extension, sur le boîtier (dossier `userdata/addon_data/script.trakt/`, réglage caché
`authorization`). Ils n'entrent jamais dans ce dépôt (`service.kodileap` n'écrit aucun jeton). Quiconque a l'accès
fichiers au boîtier peut les lire : ne pas exporter ni sauvegarder ce dossier dans un lieu public.

## Licence

GPL-2.0-only (`LICENSE.txt` du dépôt de l'extension). Dépendance d'exécution, rien n'est copié ici : compatible
avec la GPL-2.0-or-later de ce dépôt.

## Conditions

1. La version installée sur les boîtiers n'est **pas figée** : c'est celle que le dépôt officiel de Kodi publie.
   Cette évaluation vaut pour 3.9.0 ; une mise à jour de l'éditeur arrive sans relecture. À relire (domaines
   appelés, exécutions) quand le SHA du banc `essai/preparer_tiers.sh` est mis à jour.
2. Le banc `essai/preparer_tiers.sh` reste figé sur ce SHA.
3. Un compte Trakt reflète des habitudes de visionnage (donnée personnelle) : chaque personne concernée doit savoir
   que l'historique de son boîtier est envoyé à un tiers (Trakt.tv). Pas de partage social ni de profil public sans
   décision du propriétaire.
