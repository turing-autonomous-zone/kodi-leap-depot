# kodi-leap-depot — instructions pour les agents de T.A.Z.

Dépôt **public** d'extensions Kodi 21 « Omega » : `repository.kodileap` (pointe vers les pages publiées) et
`service.kodileap` (applique `service.kodileap/resources/config.json` au démarrage, puis règle les sous-titres au lancement de chaque lecture).
Publié par GitHub Pages à la fusion sur `main`. Mode d'emploi : `README.md`.

- La charte, l'équipe et les conventions sont celles de T.A.Z. : branches `<agent>/<sujet>`, une PR par ticket,
  CI verte et revue avant fusion. Code et documentation en français.
- **Dépôt public** : aucun nom de personne, adresse, chemin ou nom de machine réels ; aucun lien vers un dépôt
  privé ; aucun secret, jeton ni source vidéo (`tests/test_hygiene.py` et `scripts/secrets_check.py` le vérifient).
- Les workflows tournent sur `ubuntu-latest` (jamais auto-hébergé), actions épinglées par SHA, permissions
  minimales ; la publication ne tourne que sur `push` vers `main`, `pages: write` et `id-token: write`
  seulement dans le job de déploiement.
- Le code des extensions tourne dans le Python embarqué de Kodi : syntaxe compatible 3.8, `from __future__ import
  annotations`, stdlib seule. Logique pure dans `resources/lib/kodileap/moteur.py` (aucun import de Kodi),
  couche `xbmc` dans `kodi_api.py` ; tests contre de fausses API, jamais de réseau.
- `config.json` déclare `kodi_majeures` (versions de Kodi validées) : sur une autre majeure le service n'applique rien.
  `moteur.valider` n'accepte que ce qui figure dans ses listes d'autorisation (réglages, extensions, habillage) :
  tout le reste est refusé (échec de la construction ; ignoré et journalisé sur un boîtier).
  Le dépôt a un dossier par version majeure de Kodi (`omega/` = 21) ; la racine ne sert que `repository.kodileap`.
- **Changer `config.json` exige de passer son `version` à un entier supérieur ET d'incrémenter la version de
  `service.kodileap/addon.xml`** : sinon Kodi ne met rien à jour (la construction refuse le contenu modifié
  sans nouvelle version).
- Identifiants de réglages et de l'habillage : ceux relevés dans Kodi 21.2 (`tests/donnees/`). Ne rien deviner :
  les revérifier avec `essai/` quand Kodi change de version.
- Aucun zip tiers dans le dépôt. Rien ne s'installe sur un boîtier depuis un agent (l'essai sur boîtier revient au propriétaire ou à l'agent de terrain).
- Vérification (= la CI) :
  `uvx ruff@0.17.6 check . && uvx ruff@0.17.6 format --check . && uv run --no-project --python 3.12 python scripts/secrets_check.py scan && uv run --no-project --python 3.12 --with pytest==9.2.0 pytest -q`
