# kodi-leap-depot

Dépôt d'extensions Kodi **public** : `repository.kodileap` et `service.kodileap`. Le service applique une
configuration légère et pensée pour la télécommande (Kodi 21 « Omega », Estuary épuré, en français) sur des
boîtiers Android TV de 2 Go de RAM, puis la tient à jour toute seule : une nouvelle version publiée ici est
appliquée par tous les boîtiers.

Publié par GitHub Pages à `https://turing-autonomous-zone.github.io/kodi-leap-depot/`. Aucun secret ni aucune
donnée personnelle dans ce dépôt : les sources vidéo et les comptes (Trakt) se règlent sur chaque boîtier.

## Installation sur un boîtier (à la télécommande, une seule fois)

Intitulés de Kodi 21 en français ; en anglais : *Settings*, *System*, *Add-ons*, *Unknown sources*, *File manager*,
*Install from zip file*, *Install from repository*.

1. **Autoriser les sources inconnues** : accueil, roue dentée **Paramètres** > **Système** > **Extensions** >
   **Sources inconnues** : activer, puis accepter l'avertissement. (Si **Extensions** n'apparaît pas, passer
   l'interface en niveau « Standard » ou plus : le bouton du bas à gauche des Paramètres.)
2. **Ajouter la source web** : Paramètres > **Gestionnaire de fichiers** > **Ajouter une source** > **\<Aucun\>** >
   saisir `https://turing-autonomous-zone.github.io/kodi-leap-depot/` > nom `kodileap` > **OK**.
3. **Installer le dépôt depuis le zip** : Paramètres > **Extensions** > **Installer depuis un fichier zip** >
   `kodileap` > `repository.kodileap` > `repository.kodileap-1.0.0.zip`. Kodi affiche « Dépôt Kodi Leap installé ».
4. **Installer le service depuis le dépôt** : **Extensions** > **Installer depuis un dépôt** > **Dépôt Kodi Leap** >
   **Extensions de service** > **Kodi Leap** > **Installer**. Kodi propose d'installer aussi la langue française
   et Trakt (ses dépendances) : **OK**.
5. **Attendre une quinzaine de secondes** : l'interface passe en français, l'accueil s'épure et une notification
   « Configuration 1 appliquée » apparaît. Rien d'autre à faire.
6. **Trakt** : **Extensions** > **Mes extensions** > **Extensions programme** > **Trakt** > **Configurer** >
   **Autoriser** : un code s'affiche, à saisir sur la page d'activation de Trakt depuis un téléphone. Aucun jeton
   n'est jamais écrit dans ce dépôt.
7. **Sources vidéo** : à régler sur chaque boîtier. Médiathèque vide, **Films** (ou **Séries TV**) affiche un bouton
   **Section des fichiers** > **Ajouter des vidéos…** (l'entrée « Vidéos » de l'accueil est masquée).

### Mise à jour

Rien à faire. Quand une version plus récente de `service.kodileap` est publiée ici, Kodi la télécharge (réglage par
défaut « Installer les mises à jour automatiquement » : **Extensions** > **Mes extensions** > Kodi Leap > *Mettre à
jour auto* activé) et le service applique la nouvelle configuration au plus tard au démarrage suivant de Kodi. Il
n'applique que si le numéro de configuration (`version` de `config.json`) dépasse celui déjà appliqué, et seulement
ce qui diffère : un réglage changé à la main après l'application n'est jamais réécrit tant que la version ne change pas.

### Désactiver la mise à jour automatique de Kodi dans le Play Store

La configuration est vérifiée pour Kodi 21.x ; une mise à jour majeure (22) peut changer des identifiants de réglages
et de l'habillage. Sur le boîtier : **Google Play Store** > page de **Kodi** > menu (⋮ / *Plus*) > décocher
**Mise à jour automatique**. À vérifier sur un boîtier : les intitulés exacts varient selon la version du Play Store ;
à défaut, Play Store > profil > **Paramètres** > **Mise à jour automatique des applis** > **Ne pas mettre à jour**.
Les mises à jour des *extensions* (ce dépôt) ne dépendent pas du Play Store et restent actives.

## Ce que fait la configuration (`service.kodileap/resources/config.json`)

Les identifiants ci-dessous ont été **relevés dans un vrai Kodi 21.2** (`Settings.GetSettings`), pas devinés
(`tests/donnees/`, régénérables par `essai/`).

| Réglage Kodi | Valeur | Pourquoi |
| --- | --- | --- |
| `locale.language` | `resource.language.fr_fr` | interface en français (langue installée comme dépendance) |
| `locale.country` | `France` | région : formats de date et d'heure. Les choix dépendent de la langue : c'est le 2e réglage appliqué |
| `locale.audiolanguage` | `French` | langue audio préférée |
| `locale.subtitlelanguage` | `French` | sous-titres français quand une piste française existe (voir « Sous-titres ») |
| `filecache.buffermode` | `4` | tampon pour les sources réseau seulement |
| `filecache.memorysize` | `96` (Mo) | tampon vidéo adapté à 2 Go de RAM ; 96 est une des valeurs que le menu propose (100 serait accepté mais s'afficherait vide) |
| `filecache.readfactor` | `400` (4×) | remplit le tampon 4 fois plus vite que le débit |
| `filecache.chunksize` | `131072` | blocs de 128 Ko, adaptés à SMB et NFS |
| `myvideos.extractthumb`, `myvideos.extractchapterthumbs` | `false` | pas de miniatures extraites des vidéos |
| `pictures.generatethumbs` | `false` | pas de miniatures d'images générées |
| `lookandfeel.enablerssfeeds` | `false` | pas de flux RSS |

Ces réglages se voient dans **Paramètres** > **Lecteur** > **Langue** et, pour le cache, **Paramètres** >
**Services** > **Mise en cache** (niveau Avancé ou Expert : bouton en bas à gauche).

Extensions : `script.trakt` et `resource.language.fr_fr`, déclarées comme **dépendances** dans l'`addon.xml` du
service : Kodi les installe avec lui, depuis son dépôt officiel, sans autre question. Rien d'autre, rien hors du dépôt
officiel de Kodi. Aucune source vidéo n'est écrite : aucun chemin réseau dans ce dépôt.

### Sous-titres : ce que Kodi 21 permet vraiment

Kodi 21 n'a **pas** de réglage « sous-titres seulement si l'audio n'est pas en français ». Les choix de
`locale.subtitlelanguage` sont : `none`, `forced_only`, `original`, `default` (langue de l'interface) ou une langue.
Essayé dans Kodi 21.2 sur des fichiers à pistes audio et sous-titres français/anglais, avec l'audio préféré en français :

| Valeur | Audio anglais, sous-titres FR et EN | Audio français, sous-titres FR et EN |
| --- | --- | --- |
| `French` (retenu) | sous-titres français affichés | sous-titres français **affichés aussi** |
| `forced_only` | aucun sous-titre | aucun sous-titre |
| `default` | comme `French` (l'interface est en français) | comme `French` |

On a retenu **`French`**, l'option la plus proche : un film en version originale s'affiche sous-titré sans
intervention, au prix de sous-titres français également affichés sur une piste audio française quand le fichier en
contient une (rare : ce sont en général des pistes « forcées » ou pour malentendants). Pour l'autre compromis (jamais
de sous-titres sans action), mettre `forced_only` dans `config.json`. La règle exacte demanderait un petit
écouteur de lecture (`xbmc.Player.onAVStarted`, sans boucle) : non fait ici, hors du ticket.

### Accueil Estuary : ce qu'il permet, ce qui est fait

Estuary a un menu **fixe** : Films, Séries TV, Musique, Clips, TV, Radio, Jeux, Extensions, Images, Vidéos,
Favoris, Météo, plus la loupe, l'engrenage et l'arrêt en haut. Chaque entrée peut être **masquée** (réglage
d'habillage `HomeMenuNo<Nom>Button`, posé par `Skin.SetBool`) ; **aucune ne peut être renommée, réordonnée ni
ajoutée** (Estuary n'a pas d'éditeur de menu). Les noms sont ceux de Kodi, traduits.

Accueil obtenu (vérifié dans Kodi 21.2, voir `essai/` et les captures du ticket) :

| Voulu | Obtenu |
| --- | --- |
| Recherche | la loupe de la barre du haut (toujours présente) |
| Films | **Films** |
| Séries | **Séries TV** |
| TV | **Extensions** : Estuary y affiche une rangée « Applications Android » (condition `System.Platform.Android` dans `Home.xml`) qui lance directement Free TV, myCanal, etc. **À vérifier sur un boîtier** : non testable sous Linux. Entrée **Favoris** conservée pour les raccourcis personnels |
| En cours / Trakt | **Extensions** > « Extensions programme » > Trakt ; la rangée « en cours » de Films et de Séries TV vient de la médiathèque (Trakt la nourrit en historique) |

Masqués : Musique, Clips, TV (direct), Radio, Jeux, Images, Vidéos, Météo, ainsi que la rangée « Catégories »
(`home_no_categories_widget`).

**Widgets** : ceux d'Estuary sont fixes par entrée (Films : en cours, ajoutés récemment non vus, non vus,
aléatoires, genres, sagas ; Séries TV : en cours, épisodes récents non vus, non vus, genres, studios). Ils
n'apparaissent que si la médiathèque a du contenu. Estuary ne permet **pas** d'en retirer un à un par réglage :
la seule économie native est la rangée « Catégories » (retirée). Descendre à 2 ou 3 widgets demanderait un habillage
modifié ou minimal : voir « Suites possibles ».

**Pas d'appel de favoris Android par la config** : le JSON-RPC `Favourites.AddFavourite` accepte le type `androidapp`
mais, dans Kodi 21.2, enregistre un nom de paquet tronqué (constaté : `org.example.app` devient `pp`). Ce dépôt n'écrit
donc aucun favori ; la rangée « Applications Android » de l'entrée Extensions couvre le besoin sans cela.

### Limites connues

- **Fichiers** : l'entrée « Vidéos » (navigation par dossiers) est masquée comme demandé ; sans médiathèque remplie,
  « Films » et « Séries TV » proposent d'« Entrer dans la section Fichiers » pour ajouter une source. Si une source
  n'est pas ajoutée à la médiathèque, retirer `HomeMenuNoVideosButton` de `accueil.masquer` et le mettre dans
  `accueil.afficher` (version suivante).
- **Niveau des réglages** : la configuration ne change pas le niveau de réglages (Standard par défaut) ; le cache
  est visible en niveau Avancé.
- **Modifier la configuration à la main sur un boîtier** : respecté tant que `version` ne change pas.

## Pour les mainteneurs

- Changer la configuration : modifier `service.kodileap/resources/config.json`, passer son `version` à un entier
  supérieur **et** incrémenter la `version` de `service.kodileap/addon.xml` (la construction refuse un contenu
  modifié sans nouvelle version).
- Vérification locale (= la CI) :
  `uvx ruff@0.17.6 check . && uvx ruff@0.17.6 format --check . && uv run --no-project --python 3.12 python scripts/secrets_check.py scan && uv run --no-project --python 3.12 --with pytest pytest -q`.
- Construire le dépôt à blanc : `uv run --no-project --python 3.12 scripts/construire_depot.py --sortie site`.
- **Publication** : l'Action `Publier` ne tourne que sur `push` vers `main` (jamais sur une PR) : tests, construction
  (`addons.xml`, `.md5`, zips reproductibles, `manifeste.json`), refus d'une extension qui recule ou change sans
  nouvelle version, scan de secrets sur la sortie (zips décompressés compris), puis déploiement Pages. Seul le job de
  déploiement reçoit `pages: write` et `id-token: write`. Réglage à faire une fois dans le dépôt : **Settings** >
  **Pages** > **Source : GitHub Actions**.
- Le code des extensions tourne dans le Python embarqué de Kodi : syntaxe compatible 3.8, bibliothèque standard
  seule. La logique (`resources/lib/kodileap/moteur.py`) n'importe pas Kodi ; la couche `xbmc` est dans `kodi_api.py`.
  Le service **ne lance jamais `InstallAddon`** : Kodi 21 poserait une question à l'écran à chaque démarrage.

### Essai dans un vrai Kodi 21 (sans écran)

Le banc `essai/` construit le dépôt, le sert en local avec la langue française et Trakt, installe
`repository.kodileap` puis `service.kodileap` depuis ce dépôt comme sur un boîtier, vérifie chaque réglage par
JSON-RPC, redémarre Kodi (rien ne doit être réappliqué) et prend des captures 1920×1080.

```bash
docker build -t kodi-leap-essai essai/
essai/preparer_tiers.sh /chemin/tiers          # une fois, avec réseau : langue et Trakt, jamais commités
mkdir /chemin/sortie && chmod 777 /chemin/sortie
docker run --rm -v "$PWD":/depot:ro -v /chemin/tiers:/tiers:ro -v /chemin/sortie:/out kodi-leap-essai \
    python3 /depot/essai/essai_kodi.py
```

Il écrit aussi `kodi_reglages.json` et `estuary_reglages.json` : à recopier dans `tests/donnees/` quand Kodi change de
version, pour que les tests contrôlent les identifiants de `config.json` contre ceux du vrai Kodi.

### Suites possibles

- Écouteur de lecture pour la règle exacte des sous-titres (voir plus haut).
- Habillage minimal ou modifié pour limiter les widgets à 2 ou 3.
- Essai sur un vrai boîtier : Applications Android sur l'accueil, intitulés du Play Store, durée réelle d'une mise à
  jour de la configuration.

## Licence

GPL-2.0-or-later (`LICENSE`), en-têtes SPDX dans chaque fichier Python.
