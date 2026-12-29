# Application Launcher

Une petite appli Windows pour lancer n'importe quelle appli ou jeu depuis une seule fenetre.

## Utiliser l'appli (le plus simple)

1. Va dans l'onglet **Releases** de ce depot GitHub.
2. Telecharge **ApplicationLauncher.exe** et double-clique dessus. Python n'est pas necessaire.

> Le .exe n'est pas signe : Windows peut afficher « Windows a protege votre ordinateur ».
> Clique sur *Informations complementaires*, puis *Executer quand meme*.

## Comment s'en servir

- **Ajouter** : choisis un `.exe`, un raccourci `.lnk`, un `.bat`, `.cmd` ou `.url`.
- **Detecter mes jeux** : l'appli cherche les jeux installes de tous tes launchers.
  Une fenetre affiche **une section par launcher** (Steam, Epic Games, Ubisoft Connect, GOG,
  Battle.net, Riot Games, Xbox, Amazon Games). Si un launcher n'a aucun jeu (ou n'est pas installe),
  elle affiche « Aucun jeu dans ce launcher ».
  Coche les jeux que tu veux, puis clique sur *Ajouter la selection*.
- **Nouveautes** : a chaque ouverture, l'appli cherche en arriere-plan (en moins d'une seconde ou deux)
  les applis et jeux de ton PC : raccourcis du menu Demarrer et du Bureau, plus les dossiers `Games` / `Jeux`.
  Le bouton affiche le nombre de nouveautes. Dans la fenetre, tout est range en six categories : **Jeux**, **Launchers** (Steam, Epic...),
  **Applis** (navigateur, Discord, utilitaires), **Developpement** (Git, Python, Visual Studio...),
  **Outils Windows** (panneau de configuration, gestionnaire des taches...) et **Autres**
  (desinstallateurs, mises a jour, documentation). Les doublons « Outil (2) » sont fusionnes. Seuls les jeux nouveaux sont coches d'avance.
  *Ajouter la selection* les met dans ta liste ; *Ignorer la selection* ne les propose plus jamais.
  Rien n'est ajoute sans ton accord.
- **Lancer** : lance la ligne selectionnee (double-clic ou Entree marchent aussi).
  Un jeu detecte est lance **par son launcher** (par exemple Riot Client pour VALORANT).
- **Supprimer** : retire la ligne de la liste (touche Suppr aussi). Le fichier de l'appli n'est jamais supprime.
- La colonne **Source** indique d'ou vient chaque jeu (Steam, Riot Games, ...). Elle est vide pour ce que tu as ajoute a la main.
- La liste est **sauvegardee automatiquement**. Si un fichier a ete deplace ou desinstalle, la ligne affiche « Introuvable ».

Ta liste est enregistree ici : `%APPDATA%\ApplicationLauncher\launcher_data.json`
(copie ce fichier pour la sauvegarder ou la transferer sur un autre PC).

## Launchers reconnus

| Launcher | Comment les jeux sont trouves |
|---|---|
| Steam | fichiers des bibliotheques Steam (tous les disques) |
| Epic Games | fichiers de description des jeux installes |
| Ubisoft Connect | registre Windows |
| GOG Galaxy | registre Windows |
| Battle.net | registre Windows |
| Riot Games | fichiers de Riot Client (LoL, TFT, VALORANT, ...) |
| Xbox / Microsoft Store | dossiers `XboxGames` |
| Amazon Games | base de donnees locale du launcher |

Pas encore reconnus : EA app, Rockstar, itch.io (prevus plus tard).

## Vie privee

La detection lit seulement les fichiers et le registre de ton PC (liste des jeux installes), en lecture seule.
Elle ne se connecte a aucun compte, ne demande aucun mot de passe, et ne retient que le nom, le lancement et la source de chaque jeu.
Pour Steam, l'identifiant de compte present dans les fichiers n'est ni lu ni garde.

Le scan automatique lit seulement tes raccourcis (menu Demarrer, Bureau) et quelques dossiers de jeux.
Il garde en memoire ce que tu as deja vu ou ignore dans `%APPDATA%\ApplicationLauncher\scan_state.json`.

Securite : seules les adresses des launchers connus (`steam://`, `uplay://`, `battlenet://`, ...) peuvent etre lancees depuis la liste.

## Organisation du projet

```
application launcher/
├─ ApplicationLauncher.exe     <- l'appli (apparait apres build.bat)
├─ build.bat     <- fabrique le .exe d'un double-clic
├─ README.md     <- ce fichier
├─ CHANGELOG.md  <- l'historique des versions
├─ src/
│  ├─ launcher.py <- l'appli et sa fenetre
│  ├─ steam_library.py   <- detection des jeux Steam
│  ├─ game_launchers.py  <- detection des autres launchers
│  └─ app_scanner.py     <- detection automatique et classement (Nouveautes)
├─ tests/
│  ├─ test_launcher.py <- tests de l'appli
│  ├─ test_steam.py    <- tests de la detection Steam
│  ├─ test_game_launchers.py  <- tests de la detection des autres launchers
│  ├─ test_app_scanner.py     <- tests du scan automatique et du classement
│  └─ test_news.py     <- tests du bouton Nouveautes
└─ build/        <- fichiers temporaires (ignores)
```

## Pour les developpeurs

Lancer depuis le code (Python 3, Tkinter inclus par defaut sur Windows) :

```
python src\launcher.py
```

Lancer les tests (ils n'ecrivent jamais dans ta vraie liste et ne lancent aucun jeu) :

```
python -m unittest discover -s tests -v
```

Fabriquer le .exe : double-clique sur `build.bat`.

Voir [CHANGELOG.md](CHANGELOG.md) pour l'historique des versions.
