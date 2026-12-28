"""Application Launcher - lance n'importe quelle appli ou jeu depuis une seule fenetre.

Version 0.2 : la liste est sauvegardee et on peut retirer une entree.
"""

import json
import os
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

__version__ = "0.2"
APP_TITLE = f"Application Launcher v{__version__}"

FILETYPES = [
    ("Applications et raccourcis", "*.exe *.lnk *.bat *.cmd *.url"),
    ("Tous les fichiers", "*.*"),
]


def default_data_file():
    """Fichier de sauvegarde : %APPDATA%\\ApplicationLauncher\\launcher_data.json"""
    base = os.environ.get("APPDATA")
    folder = Path(base) if base else Path.home()
    return folder / "ApplicationLauncher" / "launcher_data.json"


def display_name(path):
    """Nom affiche dans la liste : le nom du fichier sans l'extension."""
    return Path(path).stem


def launch(path):
    """Lance une appli ou un jeu a partir de son chemin.

    Le dossier de travail est celui du programme, car beaucoup de jeux
    en ont besoin pour trouver leurs fichiers.
    Leve FileNotFoundError si le fichier n'existe pas.
    """
    target = Path(path)
    if not target.exists():
        raise FileNotFoundError(f"Fichier introuvable : {target}")
    os.startfile(str(target), cwd=str(target.parent))


def _set_aside_broken_file(data_file):
    """Garde un fichier illisible en .bak pour ne pas perdre les donnees."""
    try:
        os.replace(data_file, data_file.with_name(data_file.name + ".bak"))
    except OSError:
        pass


def load_entries(data_file):
    """Lit la liste sauvegardee. Renvoie [] si le fichier n'existe pas ou est abime."""
    data_file = Path(data_file)
    if not data_file.exists():
        return []
    try:
        raw = json.loads(data_file.read_text(encoding="utf-8"))
        items = raw["entries"]
        if not isinstance(items, list):
            raise ValueError("entries n'est pas une liste")
    except (OSError, ValueError, KeyError, TypeError):
        _set_aside_broken_file(data_file)
        return []
    entries = []
    for item in items:
        if not isinstance(item, dict):
            continue
        name, path = item.get("name"), item.get("path")
        if isinstance(name, str) and isinstance(path, str):
            entries.append({"name": name, "path": path})
    return entries


def save_entries(entries, data_file):
    """Sauvegarde la liste. Ecrit dans un fichier temporaire puis le renomme,
    pour ne jamais laisser un fichier a moitie ecrit."""
    data_file = Path(data_file)
    data_file.parent.mkdir(parents=True, exist_ok=True)
    temp_file = data_file.with_name(data_file.name + ".tmp")
    content = json.dumps({"version": 1, "entries": entries}, ensure_ascii=False, indent=2)
    temp_file.write_text(content, encoding="utf-8")
    os.replace(temp_file, data_file)


class LauncherApp:
    def __init__(self, root, data_file=None):
        self.root = root
        self.data_file = Path(data_file) if data_file else default_data_file()
        self.entries = load_entries(self.data_file)

        root.title(APP_TITLE)
        root.geometry("640x420")
        root.minsize(480, 300)

        self._build_ui()
        self.refresh_list()
        if self.entries:
            self.status.set(f"{len(self.entries)} appli(s) chargee(s).")

    def _build_ui(self):
        top = ttk.Frame(self.root, padding=10)
        top.pack(fill="x")
        add_button = ttk.Button(top, text="Ajouter", command=self.add_entry)
        add_button.pack(side="left")
        launch_button = ttk.Button(top, text="Lancer", command=self.launch_selected)
        launch_button.pack(side="left", padx=(8, 0))
        remove_button = ttk.Button(top, text="Supprimer", command=self.remove_selected)
        remove_button.pack(side="left", padx=(8, 0))

        middle = ttk.Frame(self.root, padding=(10, 0))
        middle.pack(fill="both", expand=True)
        columns = ("name", "path", "state")
        self.tree = ttk.Treeview(middle, columns=columns, show="headings", selectmode="browse")
        self.tree.heading("name", text="Nom")
        self.tree.heading("path", text="Chemin")
        self.tree.heading("state", text="Etat")
        self.tree.column("name", width=170, anchor="w")
        self.tree.column("path", width=340, anchor="w")
        self.tree.column("state", width=80, anchor="w")
        scroll = ttk.Scrollbar(middle, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scroll.set)
        self.tree.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        self.tree.bind("<Double-1>", lambda _event: self.launch_selected())
        self.tree.bind("<Return>", lambda _event: self.launch_selected())
        self.tree.bind("<Delete>", lambda _event: self.remove_selected())

        self.status = tk.StringVar(value="Ajoute une appli ou un jeu pour commencer.")
        ttk.Label(self.root, textvariable=self.status, padding=10).pack(fill="x")

    def refresh_list(self):
        """Redessine la liste. L'identifiant de chaque ligne est sa position."""
        self.tree.delete(*self.tree.get_children())
        for index, entry in enumerate(self.entries):
            state = "" if Path(entry["path"]).exists() else "Introuvable"
            values = (entry["name"], entry["path"], state)
            self.tree.insert("", "end", iid=str(index), values=values)

    def selected_index(self):
        selection = self.tree.selection()
        return int(selection[0]) if selection else None

    def _save(self):
        try:
            save_entries(self.entries, self.data_file)
        except OSError as error:
            messagebox.showerror("Sauvegarde impossible", str(error))
            return False
        return True

    def add_entry(self):
        path = filedialog.askopenfilename(title="Choisis une appli ou un jeu", filetypes=FILETYPES)
        if path:
            self.add_path(path)

    def add_path(self, path):
        """Ajoute une appli a la liste et sauvegarde. Renvoie False si deja presente."""
        path = os.path.normpath(path)
        if any(entry["path"].lower() == path.lower() for entry in self.entries):
            self.status.set("Cette appli est deja dans la liste.")
            return False
        entry = {"name": display_name(path), "path": path}
        self.entries.append(entry)
        self._save()
        self.refresh_list()
        self.tree.selection_set(str(len(self.entries) - 1))
        self.status.set(f"Ajoute : {entry['name']}")
        return True

    def remove_selected(self):
        index = self.selected_index()
        if index is None:
            self.status.set("Selectionne d'abord une appli a supprimer.")
            return
        entry = self.entries.pop(index)
        self._save()
        self.refresh_list()
        self.status.set(f"Retire de la liste : {entry['name']} (le fichier n'est pas supprime)")

    def launch_selected(self):
        index = self.selected_index()
        if index is None:
            self.status.set("Selectionne d'abord une appli dans la liste.")
            return
        entry = self.entries[index]
        try:
            launch(entry["path"])
        except OSError as error:  # FileNotFoundError est une OSError
            messagebox.showerror("Impossible de lancer", f"{entry['name']}\n\n{error}")
            self.status.set(f"Echec : {entry['name']}")
            return
        self.status.set(f"Lance : {entry['name']}")


def main():
    root = tk.Tk()
    LauncherApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
