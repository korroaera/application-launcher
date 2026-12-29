# Changelog

## v0.6 - 2026-12-29

Un meilleur tri dans la fenetre Nouveautes.

- Les applis detectees sont rangees en **six categories** au lieu de trois :
  **Jeux**, **Launchers** (Steam, Battle.net, Epic, Ubisoft Connect, EA, Riot Client, Roblox...),
  **Applis** (navigateur, Discord, 7-Zip, NVIDIA App...), **Developpement** (Git, Python, Node.js,
  Visual Studio, MSYS2, invites de commandes de Visual Studio...), **Outils Windows**
  (panneau de configuration, gestionnaire des taches, Paint, PowerShell...) et **Autres**
  (desinstallateurs, mises a jour, documentation, sites web).
- Les doublons du genre « Outil » et « Outil (2) » sont fusionnes.
- Les **Outils Windows** et les **Autres** ne comptent pas dans « Nouveautes (N) » et ne sont jamais coches d'avance.
- Sur un PC de test (141 elements trouves) : 10 jeux, 8 launchers, 16 applis, 34 developpement,
  40 outils Windows, 33 autres. Avant, 108 elements etaient melanges dans « Applis ».
- 114 tests automatiques.

Limites connues :

- Le classement reste une estimation : par exemple Visual Studio Installer et Roblox Studio sont ranges
  dans « Autres ». On peut toujours cocher ce qu'on veut a la main.
- Pas encore de tri par colonne ni de colonne « Categorie » dans la liste principale.

Prevu ensuite :

- v0.7 : apparence (themes de couleurs et de formes, style plus arrondi), logo personnalise.
- v0.8 : installateur Windows et connexion facultative aux comptes (Steam, Epic) pour voir
  aussi les jeux non installes. Cette partie est en reflexion et rien n'est decide.

## v0.5 - 2026-12-29

Detection automatique des applis et jeux, a chaque ouverture.

- Nouveau bouton **Nouveautes (N)** : l'appli cherche en arriere-plan, la fenetre reste fluide
  (le scan prend environ 1 a 3 secondes sur un PC avec 150 raccourcis).
- Sources : raccourcis du menu Demarrer et du Bureau, plus les dossiers `Games`, `Jeux`
  et `Mes jeux` a la racine des disques. Pas de fouille complete du disque.
- **Classement automatique** en trois categories :
  - **Jeux** : adresse d'un launcher (Steam, Epic...), dossier de jeux (`steamapps`, `XboxGames`,
    `Riot Games`, `Games`...), ou fichiers de moteur de jeu (Unity, Unreal).
  - **Applis** : le reste des raccourcis. Un launcher (Riot Client, Epic Launcher...) est une appli, pas un jeu.
  - **Autres** : desinstallateurs, installeurs, mises a jour, documentation, sites web, outils Windows.
    Ils ne comptent pas dans le nombre de nouveautes.
- **Proposer, jamais ajouter d'office** : seuls les jeux nouveaux sont coches d'avance.
  Boutons *Ajouter la selection* et *Ignorer la selection* (un element ignore ne revient plus).
- Les doublons (meme programme sur le Bureau et dans le menu Demarrer) sont fusionnes,
  les raccourcis casses et l'Application Launcher lui-meme sont ignores.
- Les raccourcis Epic enregistres en UTF-16 sont bien lus.
- Memoire des elements vus/ignores : `%APPDATA%\ApplicationLauncher\scan_state.json`.
- Un scan qui echoue ne gene jamais l'appli. Tout est en lecture seule.
- Nouveau module `src/app_scanner.py` et ses tests (`tests/test_app_scanner.py`, `tests/test_news.py`).
- 111 tests automatiques.

Limites connues :

- Le classement est une estimation : quelques outils peuvent etre ranges dans « Applis »
  ou « Autres » a tort (par exemple Roblox Studio, dont le raccourci pointe vers un installeur).
  Tout reste modifiable a la main : on coche ce qu'on veut.
- Les applis du Microsoft Store sans raccourci classique ne sont pas encore vues.

Prevu ensuite :

- v0.6 : jeux installes et non installes, avec installation depuis le launcher.
- v0.7 : theme et apparence, logo personnalise.

## v0.4 - 2026-12-28

Detection des jeux de tous les launchers, pas seulement Steam.

- Le bouton **Detecter Steam** devient **Detecter mes jeux**.
- La fenetre de detection affiche **une section par launcher**, avec le nombre de jeux.
  Un launcher sans jeu affiche « Aucun jeu dans ce launcher », et un launcher qui n'a
  pas pu etre lu affiche « Launcher illisible » sans empecher les autres de s'afficher.
- Launchers reconnus : Steam, Epic Games, Ubisoft Connect, GOG, Battle.net, Riot Games
  (LoL, TFT, VALORANT, ...), Xbox / Microsoft Store (par ex. Minecraft Launcher) et Amazon Games.
- Nouvelle colonne **Source** dans la liste (Steam, Riot Games, ...).
- Les jeux se lancent par leur launcher. Riot demande des arguments de lancement
  (`--launch-product=...`) : ils sont maintenant sauvegardes avec chaque jeu.
- Tout est en lecture seule : aucun compte, aucun mot de passe.
- Securite : seules les adresses des launchers connus peuvent etre lancees depuis la liste.
- Nouveau module `src/game_launchers.py` et ses tests (`tests/test_game_launchers.py`).
- 64 tests automatiques.

Limites connues :

- Les detecteurs Epic, Ubisoft, GOG et Amazon sont testes avec de faux fichiers,
  pas encore sur une vraie installation avec des jeux.
- EA app, Rockstar et itch.io ne sont pas encore reconnus.

Prevu ensuite :

- v0.5 : detection automatique des applis et jeux (.exe), avec classement jeu / appli / autre.
- v0.6 : jeux installes et non installes, avec installation depuis le launcher.
- v0.7 : theme et apparence, logo personnalise.

## v0.3 - 2026-12-28

Detection des jeux Steam.

- Bouton **Detecter Steam** : trouve les jeux Steam installes, sur tous les disques
  (Steam peut avoir plusieurs bibliotheques).
- Une fenetre liste les jeux trouves avec une **case a cocher** pour chacun :
  rien n'est ajoute sans ton accord. Les jeux deja dans la liste sont signales.
- Les jeux se lancent via Steam (`steam://rungameid/...`), sans mot de passe ni connexion.
- Les outils de Steam (Steamworks Common Redistributables, Proton, ...) sont ignores,
  ainsi que les jeux en cours de telechargement.
- Respect de la vie privee : on ne lit que le numero et le nom du jeu.
  L'identifiant de compte Steam present dans les fichiers n'est ni lu ni garde.
- Securite : seules les adresses `steam://rungameid/...` peuvent etre lancees depuis la liste.
- Nouveau module `src/steam_library.py` et nouveaux tests (`tests/test_steam.py`).

## v0.2 - 2026-12-28

Sauvegarde de la liste, suppression d'une entree et rangement du projet.

- La liste est **sauvegardee automatiquement** et rechargee au demarrage
  (`%APPDATA%\ApplicationLauncher\launcher_data.json`).
- Bouton **Supprimer** (et touche Suppr) : retire l'appli de la liste sans toucher au fichier.
- Colonne **Etat** : « Introuvable » si le fichier a ete deplace ou desinstalle.
- Ecriture securisee : si le fichier de sauvegarde est abime, il est mis de cote en `.bak`
  et l'appli demarre avec une liste vide au lieu de planter.
- **Projet range** : code dans `src/`, tests dans `tests/`.
- **`ApplicationLauncher.exe` directement a la racine du projet** apres `build.bat`
  (plus de dossier `dist/` a fouiller).
- `build.bat` : fabrique le .exe d'un double-clic.
- README reecrit pour etre comprehensible par tout le monde.
- 16 tests automatiques (11 de plus qu'en v0.1).

## v0.1 - 2026-12-28

Premiere version.

- Fenetre Tkinter avec la liste des applis et jeux.
- Bouton **Ajouter** (`.exe`, `.lnk`, `.bat`, `.cmd`, `.url`), sans doublon.
- Bouton **Lancer**, double-clic et Entree. Le dossier de travail est celui du programme.
- Message d'erreur clair si le fichier n'existe plus.
- 5 tests automatiques.
