# Changelog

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

Prevu ensuite :

- v0.4 : detection des autres launchers (Epic, Ubisoft Connect, EA app, GOG, Battle.net, Riot, Xbox, ...).
- v0.5 : detection automatique des applis et jeux (.exe), avec classement jeu / appli / autre.
- v0.6 : theme et apparence, logo personnalise.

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
