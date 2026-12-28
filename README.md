# Application Launcher

Une petite appli Windows pour lancer n'importe quelle appli ou jeu depuis une seule fenetre.

## Utiliser l'appli (le plus simple)

1. Va dans l'onglet **Releases** de ce depot GitHub.
2. Telecharge **ApplicationLauncher.exe** et double-clique dessus. Python n'est pas necessaire.

> Le .exe n'est pas signe : Windows peut afficher « Windows a protege votre ordinateur ».
> Clique sur *Informations complementaires*, puis *Executer quand meme*.

## Comment s'en servir

- **Ajouter** : choisis un `.exe`, un raccourci `.lnk`, un `.bat`, `.cmd` ou `.url`.
- **Detecter Steam** : l'appli cherche tes jeux Steam installes (sur tous tes disques).
  Coche ceux que tu veux, puis clique sur *Ajouter la selection*.
- **Lancer** : lance la ligne selectionnee (double-clic ou Entree marchent aussi).
- **Supprimer** : retire la ligne de la liste (touche Suppr aussi). Le fichier de l'appli n'est jamais supprime.
- La liste est **sauvegardee automatiquement**. Si un fichier a ete deplace ou desinstalle, la ligne affiche « Introuvable ».

Ta liste est enregistree ici : `%APPDATA%\ApplicationLauncher\launcher_data.json`
(copie ce fichier pour la sauvegarder ou la transferer sur un autre PC).

## Vie privee

La detection Steam lit seulement les fichiers de ton PC (liste des jeux installes).
Elle ne se connecte a aucun compte, ne demande aucun mot de passe, et ne retient que le nom et le numero de chaque jeu.

## Organisation du projet

```
application launcher/
├─ ApplicationLauncher.exe     <- l'appli (apparait apres build.bat)
├─ build.bat     <- fabrique le .exe d'un double-clic
├─ README.md     <- ce fichier
├─ CHANGELOG.md  <- l'historique des versions
├─ src/
│  ├─ launcher.py  <- l'appli et sa fenetre
│  └─ steam_library.py  <- detection des jeux Steam
├─ tests/
│  ├─ test_launcher.py  <- tests de l'appli
│  └─ test_steam.py     <- tests de la detection Steam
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
