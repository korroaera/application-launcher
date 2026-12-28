# Changelog

## v0.1 - 2026-12-28

Premiere version.

- Fenetre Tkinter avec la liste des applis et jeux.
- Bouton **Ajouter** (`.exe`, `.lnk`, `.bat`, `.cmd`, `.url`), sans doublon.
- Bouton **Lancer**, double-clic et Entree. Le dossier de travail est celui du programme.
- Message d'erreur clair si le fichier n'existe plus.
- 5 tests automatiques (nom affiche, fichier introuvable, lancement d'un script, creation de la fenetre).

Limites connues :

- La liste n'est pas sauvegardee (v0.2).
- Pas de suppression ni de modification d'une entree (v0.2).
- Pas de detection automatique de Steam / Epic (v0.3).
