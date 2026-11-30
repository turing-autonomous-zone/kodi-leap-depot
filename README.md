# kodi-leap-depot

Dépôt d'extensions Kodi **public** : `repository.kodileap` et `service.kodileap`. Le service applique une
configuration légère et pensée pour la télécommande (Kodi 21 « Omega », Estuary épuré, en français) sur des
boîtiers Android TV de 2 Go de RAM, puis la tient à jour toute seule : une nouvelle version publiée ici est
appliquée par tous les boîtiers.

Publié par GitHub Pages à `https://turing-autonomous-zone.github.io/kodi-leap-depot/`. Aucun secret ni aucune
donnée personnelle dans ce dépôt : les sources vidéo et les comptes (Trakt) se règlent sur chaque boîtier.

## Installer Kodi : l'APK officiel figé, pas le Play Store

Le service n'est validé que pour **Kodi 21.x**. Une box installée depuis le Play Store reçoit toujours la dernière
version de Kodi (la 22 dès sa sortie) : on n'installe donc **pas** Kodi par le Play Store.

1. Télécharger l'**APK officiel** de la version **21.x** retenue (page de téléchargement officielle de Kodi, version
   figée, architecture du boîtier : en général `arm64-v8a`, sinon `armeabi-v7a`).
2. **Vérifier son empreinte SHA-256** avant de l'installer : `sha256sum kodi-21.x-Omega-<arch>.apk` doit donner
   l'empreinte retenue pour ce fichier. **L'empreinte de référence n'est pas écrite ici** : elle se relève et se note
   au moment de choisir la version (à renseigner par le propriétaire dans cette section, avec la version choisie).
3. Installer l'APK sur le boîtier (installation d'une appli hors Play Store : réglages Android du boîtier ;
   intitulés à vérifier sur un boîtier). Un Kodi déjà installé **par le Play Store** ne se met pas à jour par-dessus un
   APK d'une autre signature : il faut le désinstaller d'abord (ses réglages sont perdus, ce qui convient à une
   première configuration).

## Installation sur un boîtier (à la télécommande, une seule fois)

Intitulés de Kodi 21 en français ; en anglais : *Settings*, *System*, *Add-ons*, *Unknown sources*, *File manager*,
*Install from zip file*, *Install from repository*. **Vus au banc** (Kodi 21.2) : l'accueil, Paramètres >
Lecteur > Langue, Services > Mise en cache, Extensions > Services, la fiche d'une extension (Dépendances, Mettre à
jour auto) et les Extensions programme. **Tous les autres intitulés de cette section (menus des étapes 1 à 4 et 6)
sont à vérifier sur un boîtier** : ils viennent de la documentation de Kodi, pas d'un essai.

1. **Autoriser les sources inconnues** (intitulés à vérifier) : accueil, roue dentée **Paramètres** > **Système** > **Extensions** >
   **Sources inconnues** : activer, puis accepter l'avertissement. (Si **Extensions** n'apparaît pas, passer
   l'interface en niveau « Standard » ou plus : le bouton du bas à gauche des Paramètres.)
2. **Ajouter la source web** (intitulés à vérifier) : Paramètres > **Gestionnaire de fichiers** > **Ajouter une
   source** > **\<Aucun\>** > saisir au clavier à l'écran, avec la télécommande, les 57 caractères de
   `https://turing-autonomous-zone.github.io/kodi-leap-depot/` (c'est l'adresse la plus courte possible pour ce
   dépôt GitHub) > nom `kodileap` > **OK**.
3. **Installer le dépôt depuis le zip** (intitulés à vérifier) : Paramètres > **Extensions** > **Installer depuis un fichier zip** >
   `kodileap` > `repository.kodileap` > le fichier `repository.kodileap-X.Y.Z.zip` (le seul). Kodi affiche « Dépôt Kodi Leap installé ».
4. **Installer le service depuis le dépôt** (intitulés à vérifier, dont « Extensions de service ») : **Extensions** > **Installer depuis un dépôt** > **Dépôt Kodi Leap** >
   **Extensions de service** > **Kodi Leap** > **Installer**. Kodi propose d'installer aussi la langue française
   et Trakt (ses dépendances) : **OK**.
5. **Attendre une quinzaine de secondes** : l'interface passe en français, l'accueil s'épure et une notification
   « Configuration 1 appliquée » apparaît. Rien d'autre à faire.
6. **Trakt** (intitulés à vérifier) : **Extensions** > **Mes extensions** > **Extensions programme** > **Trakt** > **Configurer** >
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

### Si Kodi passe quand même à une version majeure non validée (garde-fou)

Une box peut être mise à jour à la main (ou, si Kodi vient du Play Store, automatiquement). Au démarrage, le service
lit `System.BuildVersion` (ex. `21.2 (21.2.0) Git:…`, `22.0-ALPHA1 (22.0.0) Git:…`) et ne travaille que si la version
**majeure** figure dans `kodi_majeures` de `config.json` (aujourd'hui `[21]`). Sinon il **n'applique rien** : ni
réglage, ni habillage, ni écouteur de sous-titres (non validés pour cette version) ; il journalise le refus à chaque
démarrage et affiche **une seule fois par version majeure** la notification « Kodi Leap : Kodi 22 pas encore pris en
charge ». Une version illisible est refusée de la même façon. Revenir à une version validée suffit : la configuration
est alors appliquée normalement.

Si Kodi vient du Play Store malgré tout, couper sa mise à jour automatique : **Google Play Store** > page de **Kodi** >
menu (⋮ / *Plus*) > décocher **Mise à jour automatique** (intitulés à vérifier sur un boîtier). Les mises à jour des
*extensions* (ce dépôt) ne dépendent pas du Play Store.

### Un dépôt par version majeure de Kodi

`repository.kodileap` (1.1.0 et suivantes) déclare un `<dir>` par version majeure de Kodi, chacun avec ses bornes :

```xml
<dir minversion="21.0.0" maxversion="21.99.99">
  <info compressed="false">https://turing-autonomous-zone.github.io/kodi-leap-depot/omega/addons.xml</info>
  <checksum>https://turing-autonomous-zone.github.io/kodi-leap-depot/omega/addons.xml.md5</checksum>
  <datadir zip="true">https://turing-autonomous-zone.github.io/kodi-leap-depot/omega/</datadir>
</dir>
```

**Syntaxe et source.** `minversion` et `maxversion` sont des attributs de `<dir>` ; Kodi ne garde que les `<dir>` où
`minversion <= xbmc.addon <= maxversion` (`xbmc.addon` vaut `21.2.0` dans Kodi 21.2, relevé dans le Kodi du banc) et
journalise « does not have any directory matching … » s'il n'en reste aucun. Source : le code de Kodi,
`xbmc/addons/Repository.cpp` (`CRepository::CRepository` et `ParseDirConfiguration`, étiquette `21.2-Omega`).
La page `kodi.wiki` (« Add-on repositories ») n'a pas pu être lue depuis l'environnement de développement (elle
répond par un contrôle anti-robot) : la syntaxe est donc vérifiée sur le code de Kodi et au banc, pas sur le wiki.

**Disposition publiée** (un dossier par version majeure, `omega/` = Kodi 21) :

| Chemin | Contenu | Pour qui |
| --- | --- | --- |
| `omega/addons.xml` (+ `.md5`), `omega/<id>/<id>-X.zip` | `repository.kodileap` et `service.kodileap` | Kodi 21 (via le `<dir>` ci-dessus) |
| `addons.xml` (+ `.md5`), `repository.kodileap/…zip` à la **racine** | `repository.kodileap` **seul** | transition (ci-dessous) et installation par zip |

**Migration des boîtiers déjà équipés.** Un boîtier en `repository.kodileap` 1.0.0 n'a qu'un `<dir>` : la racine de
Pages. La racine continue donc de servir `addons.xml`, `addons.xml.md5` et le zip du dépôt, mais ne liste plus que
`repository.kodileap` 1.1.0 : le boîtier met à jour son dépôt depuis l'emplacement actuel, puis lit `omega/` pour le
service. Le service n'est volontairement plus à la racine : un boîtier en Kodi 22 resté sur un ancien dépôt n'y
retrouverait pas une version validée pour la 21. Cette disposition est testée au banc (voir plus bas) : un dépôt 1.0.0
tel que publié passe en 1.1.0 depuis la racine.

Un `<dir>` est indépendant des autres : une version de `service.kodileap` validée pour Kodi 22 sera publiée dans son
propre dossier, sans toucher aux boîtiers en 21.

### Passage à une nouvelle version majeure de Kodi (procédure)

1. **Banc dans la nouvelle version** : refaire l'essai de bout en bout (`essai/`) dans cette version (image à
   adapter) ; relever ses identifiants (`kodi_reglages.json`, `kodi_tous_reglages.json`, `estuary_reglages.json`) ;
   corriger `config.json` et le code si des identifiants ou l'habillage ont changé ; vérifier l'écouteur des sous-titres.
2. **Publier son dossier** : ajouter une entrée à `DOSSIERS_KODI` (`scripts/construire_depot.py`) et un `<dir>` aux
   bornes de cette version dans `repository.kodileap/addon.xml` (version du dépôt incrémentée ; la construction vérifie
   que les deux concordent). Si le service doit différer de celui de la 21, il lui faut sa propre source : la
   construction ne sait aujourd'hui servir qu'une source (voir « Limites connues ») et doit être changée **avant** de
   publier le dossier. Puis ajouter la majeure à `kodi_majeures` (ce qui touche aussi les boîtiers en 21 tant que la
   source est commune).
3. **Mettre à jour les boîtiers** : une fois le dossier publié, installer la nouvelle version de Kodi (APK figé, SHA-256
   vérifié) boîtier par boîtier ; le dépôt à jour lit le dossier de la nouvelle version.

Tant que ces trois étapes ne sont pas faites, rien n'est publié pour la nouvelle version et le garde-fou ci-dessus
protège les boîtiers qui y passeraient.

## Ce que fait la configuration (`service.kodileap/resources/config.json`)

Les identifiants ci-dessous ont été **relevés dans un vrai Kodi 21.2** (`Settings.GetSettings`), pas devinés
(`tests/donnees/`, régénérables par `essai/`).

| Réglage Kodi | Valeur | Pourquoi |
| --- | --- | --- |
| `locale.language` | `resource.language.fr_fr` | interface en français (langue installée comme dépendance) |
| `locale.country` | `France` | région : formats de date et d'heure. Les choix dépendent de la langue : c'est le 2e réglage appliqué |
| `locale.audiolanguage` | `French` | langue audio préférée |
| `locale.subtitlelanguage` | `French` | repli de Kodi pour les sous-titres ; la règle exacte est appliquée par le service (voir « Sous-titres ») |
| `filecache.buffermode` | `4` | tampon pour les sources réseau seulement |
| `filecache.memorysize` | `96` (Mo) | tampon vidéo adapté à 2 Go de RAM ; 96 est une des valeurs que le menu propose (100 serait accepté mais s'afficherait vide) |
| `filecache.readfactor` | `400` (4×) | remplit le tampon 4 fois plus vite que le débit |
| `filecache.chunksize` | `131072` | blocs de 128 Ko, adaptés à SMB et NFS |
| `myvideos.extractthumb`, `myvideos.extractchapterthumbs` | `false` | pas de miniatures extraites des vidéos |
| `pictures.generatethumbs` | `false` | pas de miniatures d'images générées |
| `lookandfeel.enablerssfeeds` | `false` | pas de flux RSS |

Ces réglages se voient dans **Paramètres** > **Lecteur** > **Langue** et, pour le cache, **Paramètres** >
**Services** > **Mise en cache** (niveau Avancé ou Expert : bouton en bas à gauche).

### Ce que la configuration peut et ne peut pas toucher

`config.json` est appliqué sur **tous** les boîtiers : une erreur, ou une modification malveillante fusionnée sur
`main`, s'y répandrait. `moteur.valider` applique donc des **listes d'autorisation** (pas de refus : tout ce qui n'est
pas listé est refusé, y compris un réglage ajouté plus tard par Kodi), avec la raison de chaque entrée en commentaire
dans `moteur.py` :

- **Réglages Kodi** (`reglages`) : seulement `locale.language`, `locale.country` et les formats d'affichage
  (`use24hourclock`, `shortdateformat`, `longdateformat`, `timeformat`, `temperatureunit`, `speedunit`),
  `locale.audiolanguage`, `locale.subtitlelanguage`, `filecache.*` (4 entiers), `myvideos.extractthumb`,
  `myvideos.extractchapterthumbs`, `pictures.generatethumbs` et `lookandfeel.enablerssfeeds`. Rien d'autre : ni serveur
  web ou télécommande réseau (`services.*`), ni sources inconnues (`addons.*`), ni proxy (`network.*`), ni code de
  verrouillage, code parental, identifiants (`gamesachievements.*`), commande lancée par Kodi
  (`pvrpowermanagement.setwakeupcmd`), chemin d'écriture ou choix d'une extension à exécuter (habillage, économiseur,
  météo, scrapers) ; `locale.language` est la seule exception, et elle désigne une extension de langue.
- **Extensions** (`extensions`) : `resource.language.fr_fr` et `script.trakt` (les dépendances du service).
- **Habillage Estuary** (`accueil`) : les 12 réglages `HomeMenuNo<Nom>Button` et `home_no_categories_widget`.

Les identifiants sont comparés après `strip().lower()` : **Kodi ignore la casse** d'un identifiant de réglage
(constaté dans Kodi 21.2 : `FILECACHE.MEMORYSIZE` se lit et s'écrit comme `filecache.memorysize`), mais **pas les
espaces** (` filecache.memorysize` est rejeté). Une variante de casse d'un réglage **autorisé** est donc normalisée
(c'est la forme normalisée qui part vers Kodi) ; celle d'un réglage **refusé** reste refusée (`Services.WebServer`
ne contourne rien). Deux écritures du même réglage sont refusées.

**À la construction du dépôt (CI), tout élément hors liste fait échouer la validation.** Sur un boîtier, le service
l'**ignore** (le reste est appliqué) et le journalise. Les listes sont contrôlées contre les 312 identifiants relevés
dans Kodi 21.2 (`tests/donnees/kodi_tous_reglages.json`) : un test paramétré refuse chacun de ceux qui n'y sont pas,
les chaînes autorisées sont gelées (toute nouvelle chaîne est relue à la main), et la configuration livrée passe.
Pour autoriser un réglage de plus : l'ajouter à `REGLAGES_AUTORISES` avec sa raison, après relevé de son type.

Extensions : `script.trakt` et `resource.language.fr_fr`, déclarées comme **dépendances** dans l'`addon.xml` du
service : Kodi les installe avec lui, depuis son dépôt officiel, sans autre question. Rien d'autre, rien hors du dépôt
officiel de Kodi. Aucune source vidéo n'est écrite : aucun chemin réseau dans ce dépôt.

### Sous-titres : français seulement si l'audio ne l'est pas

Le service applique la règle lui-même, avec un écouteur `xbmc.Player` (`onAVStarted`) :

1. au **démarrage** d'une lecture vidéo, il lit la langue de la piste audio en cours ;
2. audio français (`fre`, `fra` ou `fr`, casse indifférente, `fr-FR` accepté) : il **coupe** les sous-titres ;
3. sinon, s'il existe une piste de sous-titres française, il **sélectionne la première et l'affiche** ;
4. sinon (VO sans piste française), il ne touche à rien.

Il ne réagit qu'au démarrage d'une lecture, jamais pendant : ce que l'utilisateur change ensuite (touche
sous-titres, autre piste) est respecté jusqu'à la lecture suivante. Aucun réveil périodique : le service dort
entre deux lectures. La décision est une fonction pure (`moteur.decider_sous_titres`, testée) ; la couche `xbmc`
est mince (`kodi_api.regler_sous_titres`).

`locale.subtitlelanguage` = `French` reste le **repli** de Kodi (avant l'intervention du service, et si le
service est désactivé). Mesuré dans Kodi 21.2 avec une sortie audio fonctionnelle : Kodi seul fait déjà
sensiblement la même chose avec `French`, `original` ou `default` (sous-titres français en VO, rien sur un audio
français). Le service rend la règle **indépendante de ce réglage** : par exemple avec `none`, Kodi seul n'affiche
rien en VO, le service affiche quand même la piste française (essai réel, voir `essai/`).

### Accueil Estuary : ce qu'il permet, ce qui est fait

Estuary a un menu **fixe** : Films, Séries TV, Musique, Clips, TV, Radio, Jeux, Extensions, Images, Vidéos,
Favoris, Météo, plus la loupe, l'engrenage et l'arrêt en haut. Chaque entrée peut être **masquée** (réglage
d'habillage `HomeMenuNo<Nom>Button`, posé par `Skin.SetBool`) ; **aucune ne peut être renommée, réordonnée ni
ajoutée** (Estuary n'a pas d'éditeur de menu). Les noms sont ceux de Kodi, traduits.

**Accueil retenu : Estuary tel quel, épuré** (Films, Séries TV, Extensions, Favoris, loupe ; vérifié dans Kodi 21.2, voir `essai/`) :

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
la seule économie native est la rangée « Catégories » (retirée). L'accueil Estuary est conservé tel quel ; descendre à
2 ou 3 widgets demanderait un habillage modifié ou minimal : voir « Suites possibles ».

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
- **Autre habillage qu'Estuary** : si l'utilisateur a choisi un autre habillage, le service **ne touche pas** aux
  réglages d'habillage (ce sont ceux d'Estuary) et l'étape est comptée comme réussie : elle n'est pas retentée si
  l'utilisateur revient ensuite à Estuary avant la prochaine `version` de la configuration. C'est voulu : on
  n'impose pas un habillage.
- **Piste audio sans langue** (`und`, vide, très courant sur des fichiers locaux mal étiquetés) : traitée comme
  **non française**, donc les sous-titres français sont activés s'il y en a une (testé dans `test_moteur.py`).
- **Une seule source et un seul `config.json` pour tous les dossiers de version** : `DOSSIERS_KODI`
  (`scripts/construire_depot.py`) publie la même extension `service.kodileap/` dans chaque dossier. Conséquences :
  (a) un dossier `22` recevrait **le même service** que `omega/`, pas un service propre à la 22 ; (b) ajouter `22` à
  `kodi_majeures` change aussi ce que reçoivent les boîtiers en 21 (même `config.json`, même code) ; (c) un service
  différent pour la 22 exige de **changer la construction (une source par dossier) AVANT de publier la 22** : sinon
  la 22 recevrait un service non validé pour elle ou il faudrait retoucher celui des boîtiers en 21.
- **Fenêtre de transition** : un boîtier resté en `service.kodileap` 1.1.0 (sans garde-fou de version) qui passerait en
  Kodi 22 avant de recevoir la 1.2.0 appliquerait encore la configuration. C'est l'**APK officiel figé** (voir
  « Installer Kodi ») qui protège cette fenêtre : aucune 22 n'arrive sur un boîtier sans action manuelle.
- **Configuration invalide** (`config.json` illisible ou mal formé) : le service n'applique rien et **n'installe pas
  l'écouteur des sous-titres** (la version de Kodi validée n'est alors pas connue). Avant la 1.2.0, l'écouteur restait
  actif dans ce cas. Le refus est journalisé (« configuration ignorée »).

## Pour les mainteneurs

- Changer la configuration : modifier `service.kodileap/resources/config.json`, passer son `version` à un entier
  supérieur (y compris pour `kodi_majeures`, qui est du contenu) **et** incrémenter la `version` de `service.kodileap/addon.xml` (la construction refuse un contenu
  modifié sans nouvelle version).
- Vérification locale (= la CI) :
  `uvx ruff@0.17.6 check . && uvx ruff@0.17.6 format --check . && uv run --no-project --python 3.12 python scripts/secrets_check.py scan && uv run --no-project --python 3.12 --with pytest==9.2.0 pytest -q`.
- Construire le dépôt à blanc : `uv run --no-project --python 3.12 scripts/construire_depot.py --sortie site`.
- **Publication** : l'Action `Publier` ne tourne que sur `push` vers `main` (jamais sur une PR) : tests, construction
  (`addons.xml`, `.md5`, zips, `manifeste.json` par dossier de version), refus d'une extension qui recule ou change sans
  nouvelle version, scan de secrets sur la sortie (zips décompressés compris), puis déploiement Pages. Seul le job de
  déploiement reçoit `pages: write` et `id-token: write`. Réglage à faire une fois dans le dépôt : **Settings** >
  **Pages** > **Source : GitHub Actions**.
- Le code des extensions tourne dans le Python embarqué de Kodi : syntaxe compatible 3.8, bibliothèque standard
  seule. La logique (`resources/lib/kodileap/moteur.py`) n'importe pas Kodi ; la couche `xbmc` est dans `kodi_api.py`.
  Le service **ne lance jamais `InstallAddon`** : Kodi 21 poserait une question à l'écran à chaque démarrage.

### Essai dans un vrai Kodi 21 (sans écran)

Le banc `essai/` construit le dépôt, le sert en local avec la langue française et Trakt, installe
`repository.kodileap` **1.0.0** (celui déjà déployé), vérifie qu'il passe en 1.1.0 depuis la racine, puis installe
`service.kodileap` depuis `omega/` comme sur un boîtier, vérifie chaque réglage par
JSON-RPC, joue quatre vidéos pour contrôler la règle des sous-titres, redémarre Kodi (rien ne doit être
réappliqué), prend des captures 1920×1080 et simule un Kodi hors des bornes du `<dir>` (il doit ignorer le dépôt).

```bash
docker build -t kodi-leap-essai essai/
essai/preparer_tiers.sh /chemin/tiers          # une fois, avec réseau : langue et Trakt (SHA figés), jamais commités
essai/fabriquer_medias.sh /chemin/medias       # facultatif (ffmpeg) : vidéos d'essai pour les sous-titres
mkdir /chemin/sortie && chmod 777 /chemin/sortie
docker run --rm -v "$PWD":/depot:ro -v /chemin/tiers:/tiers:ro -v /chemin/medias:/medias:ro \
    -v /chemin/sortie:/out kodi-leap-essai python3 /depot/essai/essai_kodi.py
```

Il écrit aussi `kodi_reglages.json`, `kodi_tous_reglages.json` et `estuary_reglages.json` : à recopier dans `tests/donnees/` quand Kodi change de
version, pour que les tests contrôlent les identifiants de `config.json` contre ceux du vrai Kodi.

### Suites possibles

- Habillage minimal ou modifié pour limiter les widgets à 2 ou 3.
- Essai sur un vrai boîtier : Applications Android sur l'accueil, intitulés du Play Store, durée réelle d'une mise à
  jour de la configuration.

## Licence

GPL-2.0-or-later (`LICENSE`), en-têtes SPDX dans chaque fichier Python.
