# Changelog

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

Prevu ensuite :

- v0.3 : detection automatique des jeux Steam / Epic.
- v0.4 : theme et apparence, logo personnalise.

## v0.1 - 2026-12-28

Premiere version.

- Fenetre Tkinter avec la liste des applis et jeux.
- Bouton **Ajouter** (`.exe`, `.lnk`, `.bat`, `.cmd`, `.url`), sans doublon.
- Bouton **Lancer**, double-clic et Entree. Le dossier de travail est celui du programme.
- Message d'erreur clair si le fichier n'existe plus.
- 5 tests automatiques.
