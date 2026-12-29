"""Application Launcher - lance n'importe quelle appli ou jeu depuis une seule fenetre.

Version 0.5 : detection automatique des applis et jeux a chaque ouverture (scan leger en
arriere-plan), classes en jeux / applis / autres, proposes dans la fenetre "Nouveautes".
"""

import json
import os
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

import app_scanner
import game_launchers

__version__ = "0.5"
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


def is_uri(path):
    """Vrai pour une adresse (steam://..., shell:AppsFolder\\...) et non un fichier."""
    return "://" in path or path.lower().startswith("shell:")


def display_name(path):
    """Nom affiche dans la liste : le nom du fichier sans l'extension."""
    return Path(path).stem


def entry_key(item):
    """Identifie une appli : meme chemin et memes arguments = meme appli."""
    return (item["path"].lower(), item.get("args", "").lower())


def source_of(entry):
    """Origine affichee : le launcher, ou rien pour une appli ajoutee a la main."""
    if entry.get("source"):
        return entry["source"]
    return "Steam" if entry["path"].lower().startswith("steam://") else ""


def launch(path, args=""):
    """Lance une appli ou un jeu a partir de son chemin ou de son adresse.

    Pour un fichier, le dossier de travail est celui du programme, car beaucoup
    de jeux en ont besoin pour trouver leurs fichiers.
    Leve une OSError (FileNotFoundError, PermissionError) si le lancement est impossible.
    """
    path = str(path)  # accepte aussi un objet Path
    if is_uri(path):
        if not path.lower().startswith(game_launchers.ALLOWED_URI_PREFIXES):
            raise PermissionError(f"Adresse non autorisee : {path}")
        os.startfile(path)
        return
    target = Path(path)
    if not target.exists():
        raise FileNotFoundError(f"Fichier introuvable : {target}")
    if args:
        os.startfile(str(target), arguments=args, cwd=str(target.parent))
    else:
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
        if not (isinstance(name, str) and isinstance(path, str)):
            continue
        entry = {"name": name, "path": path}
        for optional in ("args", "source"):
            if isinstance(item.get(optional), str) and item[optional]:
                entry[optional] = item[optional]
        entries.append(entry)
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


class GamePickerDialog:
    """Fenetre qui liste des jeux ou applis detectes avec une case a cocher pour chacun.

    Avec sections = [(titre, elements, erreur), ...], chaque section a sa ligne de titre,
    et une section vide affiche un texte (par defaut "Aucun jeu dans ce launcher").
    Un element peut avoir "preselect": False (decoche d'avance) et "new": True (note Nouveau).
    Avec on_ignore, un bouton "Ignorer la selection" est ajoute."""

    CHECKED = "\u2611"
    UNCHECKED = "\u2610"
    EMPTY_TEXT = "Aucun jeu dans ce launcher"

    def __init__(
        self, parent, title, games, existing_keys, on_confirm, sections=None, empty_text=None, on_ignore=None
    ):
        if sections is None:
            sections = [(None, games, None)]
        else:
            games = [game for _, found, _ in sections for game in found]
        self.games = games
        self.on_confirm = on_confirm
        self.on_ignore = on_ignore
        self.empty_text = empty_text or self.EMPTY_TEXT
        self.checked = {}
        self.known = set()

        self.window = tk.Toplevel(parent)
        self.window.title(title)
        self.window.geometry("700x560")
        self.window.minsize(460, 300)
        self.window.transient(parent)

        columns = ("check", "name", "source", "note")
        self.tree = ttk.Treeview(self.window, columns=columns, show="headings", selectmode="none")
        self.tree.heading("check", text="")
        self.tree.heading("name", text="Nom")
        self.tree.heading("source", text="Source")
        self.tree.heading("note", text="")
        self.tree.column("check", width=40, anchor="center", stretch=False)
        self.tree.column("name", width=300, anchor="w")
        self.tree.column("source", width=130, anchor="w")
        self.tree.column("note", width=140, anchor="w")
        self.tree.tag_configure("header", background="#dcdcdc")
        self.tree.tag_configure("empty", foreground="#777777")
        self.tree.pack(fill="both", expand=True, padx=10, pady=(10, 0))
        self.tree.bind("<Button-1>", self._on_click)

        index = 0
        for number, (label, found, error) in enumerate(sections):
            if label is not None:
                count = f"{len(found)} element(s)" if found else "aucun"
                self.tree.insert(
                    "", "end", iid=f"h{number}", values=("", label, "", count), tags=("header",)
                )
                if error:
                    text = f"Launcher illisible : {error}"
                    self.tree.insert("", "end", iid=f"e{number}", values=("", text, "", ""), tags=("empty",))
                elif not found:
                    self.tree.insert(
                        "", "end", iid=f"e{number}", values=("", self.empty_text, "", ""), tags=("empty",)
                    )
            for game in found:
                iid = str(index)
                index += 1
                already = entry_key(game) in existing_keys
                if already:
                    self.known.add(iid)
                self.checked[iid] = (not already) and game.get("preselect", True)
                if already:
                    note = "Deja dans la liste"
                elif game.get("new"):
                    note = "Nouveau"
                else:
                    note = ""
                values = (self._box(iid), game["name"], game.get("source", ""), note)
                self.tree.insert("", "end", iid=iid, values=values)

        buttons = ttk.Frame(self.window, padding=10)
        buttons.pack(fill="x")
        ttk.Button(buttons, text="Tout cocher", command=lambda: self.set_all(True)).pack(side="left")
        ttk.Button(buttons, text="Tout decocher", command=lambda: self.set_all(False)).pack(
            side="left", padx=(8, 0)
        )
        ttk.Button(buttons, text="Annuler", command=self.window.destroy).pack(side="right")
        ttk.Button(buttons, text="Ajouter la selection", command=self.confirm).pack(
            side="right", padx=(0, 8)
        )
        if on_ignore:
            ttk.Button(buttons, text="Ignorer la selection", command=self.ignore).pack(
                side="right", padx=(0, 8)
            )

        try:
            self.window.grab_set()
        except tk.TclError:
            pass  # fenetre pas encore visible (cas des tests)

    def _box(self, iid):
        return self.CHECKED if self.checked[iid] else self.UNCHECKED

    def _refresh_row(self, iid):
        self.tree.set(iid, "check", self._box(iid))

    def _on_click(self, event):
        iid = self.tree.identify_row(event.y)
        if iid:
            self.toggle(iid)
        return "break"

    def toggle(self, iid):
        """Coche ou decoche un element (sans effet sur un titre, une ligne vide ou un element deja dans la liste)."""
        if iid not in self.checked or iid in self.known:
            return
        self.checked[iid] = not self.checked[iid]
        self._refresh_row(iid)

    def set_all(self, value):
        for iid in self.checked:
            if iid not in self.known:
                self.checked[iid] = value
                self._refresh_row(iid)

    def selected_games(self):
        return [game for index, game in enumerate(self.games) if self.checked[str(index)]]

    def confirm(self):
        chosen = self.selected_games()
        self.window.destroy()
        self.on_confirm(chosen)

    def ignore(self):
        chosen = self.selected_games()
        self.window.destroy()
        if self.on_ignore:
            self.on_ignore(chosen)


class LauncherApp:
    def __init__(self, root, data_file=None, auto_scan=False, scanner=None):
        self.root = root
        self.data_file = Path(data_file) if data_file else default_data_file()
        self.state_file = self.data_file.with_name("scan_state.json")
        self.entries = load_entries(self.data_file)
        self.scan_candidates = []
        self.scan_visible = []
        self._scan_thread = None
        self._scan_result = None
        self._scan_done = False

        root.title(APP_TITLE)
        root.geometry("780x440")
        root.minsize(560, 300)

        self._build_ui()
        self.refresh_list()
        if self.entries:
            self.status.set(f"{len(self.entries)} appli(s) chargee(s).")
        if auto_scan:
            self.start_background_scan(scanner)

    def _build_ui(self):
        top = ttk.Frame(self.root, padding=10)
        top.pack(fill="x")
        add_button = ttk.Button(top, text="Ajouter", command=self.add_entry)
        add_button.pack(side="left")
        launch_button = ttk.Button(top, text="Lancer", command=self.launch_selected)
        launch_button.pack(side="left", padx=(8, 0))
        remove_button = ttk.Button(top, text="Supprimer", command=self.remove_selected)
        remove_button.pack(side="left", padx=(8, 0))
        detect_button = ttk.Button(top, text="Detecter mes jeux", command=self.detect_games)
        detect_button.pack(side="right")
        self.news_button = ttk.Button(top, text="Nouveautes", command=self.show_news)
        self.news_button.pack(side="right", padx=(0, 8))

        middle = ttk.Frame(self.root, padding=(10, 0))
        middle.pack(fill="both", expand=True)
        columns = ("name", "source", "path", "state")
        self.tree = ttk.Treeview(middle, columns=columns, show="headings", selectmode="browse")
        self.tree.heading("name", text="Nom")
        self.tree.heading("source", text="Source")
        self.tree.heading("path", text="Chemin")
        self.tree.heading("state", text="Etat")
        self.tree.column("name", width=190, anchor="w")
        self.tree.column("source", width=110, anchor="w")
        self.tree.column("path", width=300, anchor="w")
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
            path = entry["path"]
            missing = not is_uri(path) and not Path(path).exists()
            shown = f"{path} {entry['args']}" if entry.get("args") else path
            values = (entry["name"], source_of(entry), shown, "Introuvable" if missing else "")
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
        if any(entry["path"].lower() == path.lower() and not entry.get("args") for entry in self.entries):
            self.status.set("Cette appli est deja dans la liste.")
            return False
        entry = {"name": display_name(path), "path": path}
        self.entries.append(entry)
        self._save()
        self.refresh_list()
        self.tree.selection_set(str(len(self.entries) - 1))
        self.status.set(f"Ajoute : {entry['name']}")
        return True

    def add_games(self, games):
        """Ajoute des jeux detectes (nom, chemin, arguments, source). Renvoie le nombre ajoute."""
        known = {entry_key(entry) for entry in self.entries}
        added = 0
        for game in games:
            if entry_key(game) in known:
                continue
            known.add(entry_key(game))
            entry = {"name": game["name"], "path": game["path"]}
            for optional in ("args", "source"):
                if game.get(optional):
                    entry[optional] = game[optional]
            self.entries.append(entry)
            added += 1
        if added:
            self._save()
            self.refresh_list()
            self.status.set(f"{added} jeu(x) ajoute(s).")
        else:
            self.status.set("Aucun jeu ajoute.")
        return added

    def detect_games(self):
        sections = game_launchers.find_games_by_launcher()
        games = [game for _, found, _ in sections for game in found]
        errors = [f"{label} : {error}" for label, _, error in sections if error]
        existing = {entry_key(entry) for entry in self.entries}
        if games:
            note = f"{len(games)} jeu(x) trouve(s)."
        else:
            note = "Aucun jeu trouve."
        if errors:
            note += f" Attention : {len(errors)} launcher(s) n'ont pas pu etre lus."
        self.status.set(note)
        GamePickerDialog(self.root, "Jeux detectes", games, existing, self.add_games, sections=sections)

    # ------------------------------------------------------------ Nouveautes (scan automatique)

    def start_background_scan(self, scanner=None):
        """Lance le scan dans un thread : la fenetre reste fluide pendant la recherche."""
        scanner = scanner or app_scanner.find_candidates
        self._scan_done = False
        self._scan_result = None
        self.news_button.configure(text="Recherche...")
        self._scan_thread = threading.Thread(target=self._scan_worker, args=(scanner,), daemon=True)
        self._scan_thread.start()
        self.root.after(250, self._poll_scan)

    def _scan_worker(self, scanner):
        try:
            result = list(scanner())
        except Exception:  # un scan rate ne doit jamais gener l'appli
            result = []
        self._scan_result = result
        self._scan_done = True

    def _poll_scan(self):
        if not self._scan_done:
            self.root.after(250, self._poll_scan)
            return
        self.on_scan_done(self._scan_result)

    def on_scan_done(self, candidates):
        self.scan_candidates = candidates
        self._scan_done = True
        self.refresh_news()
        news = app_scanner.count_new(self.scan_visible)
        if news:
            self.status.set(f"{news} nouveaute(s) trouvee(s) : clique sur Nouveautes.")

    def refresh_news(self):
        """Recalcule ce qui est propose (hors liste et hors ignores) et le compteur du bouton."""
        state = app_scanner.load_state(self.state_file)
        existing = {entry_key(entry) for entry in self.entries}
        self.scan_visible = app_scanner.visible_candidates(self.scan_candidates, existing, state)
        news = app_scanner.count_new(self.scan_visible)
        self.news_button.configure(text=f"Nouveautes ({news})")

    def _save_scan_state(self, state):
        try:
            app_scanner.save_state(state, self.state_file)
        except OSError:
            pass  # la memoire des "vus" n'est pas vitale

    def show_news(self):
        if not self._scan_done:
            if self._scan_thread is None:
                self.start_background_scan()
            self.status.set("Recherche en cours, reessaie dans un instant.")
            return
        self.refresh_news()
        if not self.scan_visible:
            messagebox.showinfo(
                "Nouveautes",
                "Rien de nouveau : tout ce qui a ete detecte est deja dans ta liste (ou ignore).",
            )
            return
        existing = {entry_key(entry) for entry in self.entries}
        sections = app_scanner.group_by_category(self.scan_visible)
        GamePickerDialog(
            self.root,
            "Nouveautes : applis et jeux detectes",
            self.scan_visible,
            existing,
            self.add_scanned,
            sections=sections,
            empty_text="Rien dans cette categorie",
            on_ignore=self.ignore_scanned,
        )
        state = app_scanner.load_state(self.state_file)
        state["seen"] |= {app_scanner.scan_key(item) for item in self.scan_visible}
        self._save_scan_state(state)
        self.refresh_news()

    def add_scanned(self, chosen):
        """Ajoute les elements coches dans la fenetre Nouveautes."""
        added = self.add_games(chosen)
        if added:
            self.status.set(f"{added} element(s) ajoute(s).")
        self.refresh_news()
        return added

    def ignore_scanned(self, chosen):
        """Ne plus jamais proposer les elements coches."""
        state = app_scanner.load_state(self.state_file)
        state["ignored"] |= {app_scanner.scan_key(item) for item in chosen}
        self._save_scan_state(state)
        self.refresh_news()
        self.status.set(f"{len(chosen)} element(s) ignore(s).")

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
            launch(entry["path"], entry.get("args", ""))
        except OSError as error:  # FileNotFoundError et PermissionError sont des OSError
            messagebox.showerror("Impossible de lancer", f"{entry['name']}\n\n{error}")
            self.status.set(f"Echec : {entry['name']}")
            return
        self.status.set(f"Lance : {entry['name']}")


def main():
    root = tk.Tk()
    LauncherApp(root, auto_scan=True)
    root.mainloop()


if __name__ == "__main__":
    main()
