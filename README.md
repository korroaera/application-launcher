# Application Launcher

Une petite appli Windows pour lancer n'importe quelle appli ou jeu depuis une seule fenetre.

## Lancer

Il faut Python 3 (avec Tkinter, inclus par defaut sur Windows).

```
python launcher.py
```

## Utilisation (v0.1)

- **Ajouter** : choisis un `.exe`, un raccourci `.lnk`, un `.bat`, `.cmd` ou `.url`.
- **Lancer** : lance la ligne selectionnee. Le double-clic ou la touche Entree marchent aussi.
- La liste n'est pas encore sauvegardee : elle se vide a la fermeture (prevu en v0.2).

## Tests

```
python -m unittest -v
```

Voir [CHANGELOG.md](CHANGELOG.md) pour l'historique des versions.
