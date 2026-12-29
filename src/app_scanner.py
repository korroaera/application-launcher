"""Detection automatique des applis et jeux (v0.5).

Tout est en lecture seule : on lit les raccourcis du menu Demarrer et du Bureau, et
quelques dossiers de jeux. Rien n'est ajoute a la liste sans l'accord de l'utilisateur.
Chaque element trouve est classe : jeu, appli ou autre (outils, desinstallateurs...).
"""

import json
import os
import re
import string
import subprocess
import tempfile
from pathlib import Path

import game_launchers

CATEGORY_GAME = "Jeux"
CATEGORY_LAUNCHER = "Launchers"
CATEGORY_APP = "Applis"
CATEGORY_DEV = "Developpement"
CATEGORY_WINDOWS = "Outils Windows"
CATEGORY_OTHER = "Autres (outils, desinstallateurs)"
CATEGORIES = (
    CATEGORY_GAME,
    CATEGORY_LAUNCHER,
    CATEGORY_APP,
    CATEGORY_DEV,
    CATEGORY_WINDOWS,
    CATEGORY_OTHER,
)
# Ces categories ne comptent pas dans « Nouveautes (N) » et ne sont jamais cochees d'avance.
QUIET_CATEGORIES = (CATEGORY_WINDOWS, CATEGORY_OTHER)

WINDOWS_DIR = os.environ.get("windir", r"C:\Windows").lower()

LAUNCHER_NAMES = re.compile(
    r"^(steam|battle\.net|epic games launcher|ubisoft connect|ubisoft game launcher|ea|ea app|ea desktop"
    r"|origin|gog galaxy|riot client|client riot|rockstar games launcher|itch|amazon games|xbox"
    r"|minecraft launcher|roblox|roblox player|geforce experience|playnite)$",
    re.IGNORECASE,
)
DEV_NAMES = re.compile(
    r"^git( |$)|python|idle \(|pydoc|node\.js|^ruby|msys2|visual studio|vs code|^developer (command|powershell)"
    r"|native tools|cross tools|wireshark|software development kit|app cert kit|application verifier"
    r"|debuggable package|windows terminal|docker|android studio|jetbrains|intellij|pycharm|postman"
    r"|github desktop|sublime|unity hub",
    re.IGNORECASE,
)
WINDOWS_NAMES = re.compile(
    r"^(control panel|panneau de configuration|task manager|gestionnaire des taches|registry editor"
    r"|notepad|paint|wordpad|windows powershell.*|command prompt|invite de commandes|character map"
    r"|magnify|narrator|on-screen keyboard|snipping tool|quick assist|remote desktop connection"
    r"|resource monitor|system information|system configuration|steps recorder|speech recognition"
    r"|run|file explorer|explorateur de fichiers|windows media player|windows fax and scan|disk cleanup"
    r"|dfrgui|iscsi initiator|odbc data sources.*|recoverydrive|memory diagnostics tool"
    r"|math input panel|app recovery|administrative tools|immersive control panel|internet explorer"
    r"|computer|calculator|calculatrice|services)$",
    re.IGNORECASE,
)

SOURCE_START_MENU = "Menu Demarrer"
SOURCE_DESKTOP = "Bureau"
SOURCE_GAME_FOLDER = "Dossier de jeux"

MAX_SHORTCUTS = 1500
GAME_ROOT_NAMES = ("Games", "Jeux", "Mes jeux")
GAME_PATH_PARTS = {
    "steamapps", "xboxgames", "riot games", "epic games", "gog games", "games", "jeux", "mes jeux",
}

# Mots qui signalent un outil et non une vraie appli (desinstallateur, mise a jour, aide...).
JUNK = re.compile(
    r"uninstall|unins\d|desinstall|d\u00e9sinstall|setup|install|updat|redist|crash|helper"
    r"|readme|licen[cs]e|documentation|manuel|manual|release notes|notes de version"
    r"|site web|website|report|rapport|reparer|repair",
    re.IGNORECASE,
)
# Un launcher n'est pas un jeu, meme s'il est range dans un dossier de jeux.
LAUNCHER_HINT = re.compile(r"launcher|client|battle\.net|steam|gog galaxy|ubisoft connect|ea app", re.IGNORECASE)


# ---------------------------------------------------------------- Classement

def has_engine_marker(folder):
    """Vrai si le dossier contient les fichiers typiques d'un moteur de jeu (Unity, Unreal)."""
    try:
        if (folder / "UnityPlayer.dll").exists() or (folder / "UnityCrashHandler64.exe").exists():
            return True
    except OSError:
        return False
    return "binaries" in {part.lower() for part in folder.parts}


def classify_app(name, target=""):
    """Sous-categorie d'une appli (ni jeu ni outil a cacher) : launcher, developpement, Windows ou appli."""
    if LAUNCHER_NAMES.search(name.strip()):
        return CATEGORY_LAUNCHER
    if DEV_NAMES.search(name):
        return CATEGORY_DEV
    if WINDOWS_NAMES.search(name.strip()):
        return CATEGORY_WINDOWS
    if target and target.lower().startswith(WINDOWS_DIR + "\\"):
        return CATEGORY_WINDOWS
    return CATEGORY_APP


def base_name(name):
    """Nom sans le numero de doublon ajoute par Windows : « Outil (2) » devient « outil »."""
    return re.sub(r"\s*\(\d+\)$", "", name).strip().lower()


def classify(name, target="", url=""):
    """Classe un element : jeu, launcher, appli, developpement, outil Windows ou autre."""
    if url:
        if url.lower().startswith(game_launchers.ALLOWED_URI_PREFIXES):
            return CATEGORY_GAME
        return CATEGORY_OTHER
    target_name = Path(target).name if target else ""
    if JUNK.search(name) or JUNK.search(target_name):
        return CATEGORY_OTHER
    if not target:
        return classify_app(name)  # raccourci dont on ne connait pas la cible (appli du Store...)
    path = Path(target)
    if path.suffix.lower() not in (".exe", ".bat", ".cmd"):
        return CATEGORY_OTHER  # dossier, document, page web...
    in_game_folder = bool({part.lower() for part in path.parts} & GAME_PATH_PARTS)
    if in_game_folder and not LAUNCHER_HINT.search(name):
        return CATEGORY_GAME
    if has_engine_marker(path.parent):
        return CATEGORY_GAME
    return classify_app(name, target)


# ---------------------------------------------------------------- Raccourcis

def shortcut_locations(environ=None):
    """Dossiers a lire : menu Demarrer (commun et personnel) et Bureau. Renvoie (dossier, source)."""
    env = os.environ if environ is None else environ
    specs = (
        ("ProgramData", r"Microsoft\Windows\Start Menu\Programs", SOURCE_START_MENU),
        ("APPDATA", r"Microsoft\Windows\Start Menu\Programs", SOURCE_START_MENU),
        ("USERPROFILE", "Desktop", SOURCE_DESKTOP),
        ("PUBLIC", "Desktop", SOURCE_DESKTOP),
        ("OneDrive", "Desktop", SOURCE_DESKTOP),
        ("OneDrive", "Bureau", SOURCE_DESKTOP),
    )
    places = []
    for variable, sub, source in specs:
        base = env.get(variable)
        if not base:
            continue
        folder = Path(base) / sub
        if folder.is_dir() and all(folder != known for known, _ in places):
            places.append((folder, source))
    return places


def list_shortcuts(places, limit=MAX_SHORTCUTS):
    """Liste les raccourcis .lnk et .url. Renvoie [(chemin, source)] (limite pour rester leger)."""
    found = []
    for folder, source in places:
        for root, _dirs, files in os.walk(folder):
            for filename in files:
                if filename.lower().endswith((".lnk", ".url")):
                    found.append((Path(root) / filename, source))
                    if len(found) >= limit:
                        return found
    return found


def read_url_file(path):
    """Renvoie l'adresse (URL=...) d'un raccourci Internet .url, ou une chaine vide.

    Les raccourcis d'Epic sont enregistres en UTF-16 : on reconnait l'encodage grace a son debut."""
    try:
        raw = Path(path).read_bytes()
    except OSError:
        return ""
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        text = raw.decode("utf-16", errors="ignore")
    else:
        text = raw.decode("utf-8-sig", errors="ignore")
    for line in text.splitlines():
        if line.strip().lower().startswith("url="):
            return line.strip()[4:].strip()
    return ""


# Windows sait lire un .lnk (cible + arguments) : on lui demande, en une seule fois.
RESOLVE_SCRIPT = (
    "[Console]::OutputEncoding=[Text.Encoding]::UTF8;"
    "$sh=New-Object -ComObject WScript.Shell;"
    "foreach($p in (Get-Content -LiteralPath $env:LAUNCHER_LNK_LIST -Encoding UTF8)){"
    "try{$l=$sh.CreateShortcut($p);Write-Output ($p+[char]9+$l.TargetPath+[char]9+$l.Arguments)}catch{}}"
)


def resolve_shortcuts(paths, runner=subprocess.run):
    """Lit la cible et les arguments de raccourcis .lnk. Renvoie {chemin: (cible, arguments)}.

    En cas de probleme (PowerShell absent, delai depasse...), renvoie {} : le scan continue
    sans connaitre les cibles."""
    paths = [str(path) for path in paths]
    if not paths:
        return {}
    list_file = None
    try:
        with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8") as handle:
            handle.write("\n".join(paths))
            list_file = handle.name
        environment = dict(os.environ, LAUNCHER_LNK_LIST=list_file)
        result = runner(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command", RESOLVE_SCRIPT],
            capture_output=True,
            timeout=60,
            env=environment,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        output = result.stdout.decode("utf-8-sig", errors="replace")
    except (OSError, subprocess.SubprocessError):
        return {}
    finally:
        if list_file:
            try:
                os.remove(list_file)
            except OSError:
                pass
    targets = {}
    for line in output.splitlines():
        parts = line.split("\t")
        if len(parts) >= 3:
            targets[parts[0]] = (parts[1], "\t".join(parts[2:]))
    return targets


# ---------------------------------------------------------------- Candidats

def make_candidate(name, path, source, category, identity, target="", target_args=""):
    return {
        "name": name,
        "path": path,
        "args": "",
        "source": source,
        "category": category,
        "identity": identity,
        "target": target,
        "target_args": target_args,
    }


def candidate_from_shortcut(path, source, targets):
    """Transforme un raccourci en candidat, ou None s'il faut l'ignorer."""
    name = path.stem
    if name.lower() == "application launcher":
        return None
    if path.suffix.lower() == ".url":
        url = read_url_file(path)
        category = classify(name, url=url)
        if url and category == CATEGORY_GAME:
            return make_candidate(name, url, source, category, f"url:{url.lower()}")
        return make_candidate(name, str(path), source, category, f"url:{url.lower() or str(path).lower()}")
    target, arguments = targets.get(str(path), ("", ""))
    if target and Path(target).name.lower() == "applicationlauncher.exe":
        return None
    if target and not os.path.exists(target):
        return None  # raccourci casse
    category = classify(name, target)
    identity = f"{target.lower()}|{arguments.lower()}" if target else f"name:{name.lower()}"
    return make_candidate(name, str(path), source, category, identity, target, arguments)


def find_game_roots(drives=None):
    """Dossiers de jeux generiques (Games, Jeux...) a la racine des disques."""
    if drives is None:
        lister = getattr(os, "listdrives", None)
        drives = lister() if lister else [f"{letter}:\\" for letter in string.ascii_uppercase]
    roots = []
    for drive in drives:
        for name in GAME_ROOT_NAMES:
            folder = Path(drive) / name
            try:
                if folder.is_dir():
                    roots.append(folder)
            except OSError:
                pass
    return roots


def main_executable(folder):
    """Le plus gros .exe du dossier (ou d'un sous-dossier direct), hors outils. None si aucun."""
    best, best_size = None, -1
    try:
        for exe in list(folder.glob("*.exe")) + list(folder.glob("*/*.exe")):
            if JUNK.search(exe.stem):
                continue
            size = exe.stat().st_size
            if size > best_size:
                best, best_size = exe, size
    except OSError:
        pass
    return best


def candidates_from_game_folders(roots):
    found = []
    for root in roots:
        try:
            folders = sorted(path for path in root.iterdir() if path.is_dir())
        except OSError:
            continue
        for folder in folders:
            exe = main_executable(folder)
            if exe is None:
                continue
            found.append(
                make_candidate(
                    folder.name, str(exe), SOURCE_GAME_FOLDER, CATEGORY_GAME, f"{str(exe).lower()}|", str(exe), ""
                )
            )
    return found


def find_candidates(resolver=None, places=None, game_roots=None):
    """Cherche les applis et jeux de ce PC. Renvoie la liste des candidats (sans doublon)."""
    resolver = resolver or resolve_shortcuts
    places = shortcut_locations() if places is None else places
    game_roots = find_game_roots() if game_roots is None else game_roots
    shortcuts = list_shortcuts(places)
    targets = resolver([path for path, _ in shortcuts if path.suffix.lower() == ".lnk"])
    candidates = []
    seen = set()
    seen_names = set()
    found = [candidate_from_shortcut(path, source, targets) for path, source in shortcuts]
    found.extend(candidates_from_game_folders(game_roots))
    for candidate in found:
        if candidate is None or candidate["identity"] in seen:
            continue
        seen.add(candidate["identity"])
        name_key = (base_name(candidate["name"]), candidate["category"])
        if name_key in seen_names:
            continue  # « Outil » et « Outil (2) » : on n'en propose qu'un
        seen_names.add(name_key)
        candidates.append(candidate)
    return candidates


# ---------------------------------------------------------------- Memoire (vus / ignores)

def scan_key(item):
    return f"{item['path'].lower()}|{item.get('args', '').lower()}"


def load_state(state_file):
    """Lit ce que l'utilisateur a deja vu ou ignore. Fichier absent ou abime : tout est vide."""
    try:
        raw = json.loads(Path(state_file).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raw = None
    state = {"ignored": set(), "seen": set()}
    if isinstance(raw, dict):
        for key in state:
            items = raw.get(key)
            if isinstance(items, list):
                state[key] = {item for item in items if isinstance(item, str)}
    return state


def save_state(state, state_file):
    """Ecrit dans un fichier temporaire puis le renomme (jamais de fichier a moitie ecrit)."""
    state_file = Path(state_file)
    state_file.parent.mkdir(parents=True, exist_ok=True)
    temp_file = state_file.with_name(state_file.name + ".tmp")
    content = {key: sorted(state[key]) for key in ("ignored", "seen")}
    temp_file.write_text(json.dumps(content, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(temp_file, state_file)


def visible_candidates(candidates, existing_keys, state):
    """Retire ce qui est deja dans la liste ou ignore. Ajoute 'new' et 'preselect'.

    Seuls les jeux nouveaux sont coches d'avance : les applis, c'est a toi de choisir."""
    visible = []
    for candidate in candidates:
        key = scan_key(candidate)
        if key in state["ignored"]:
            continue
        known = (candidate["path"].lower(), "") in existing_keys
        if candidate["target"]:
            known = known or (candidate["target"].lower(), candidate["target_args"].lower()) in existing_keys
        if known:
            continue
        is_new = key not in state["seen"]
        preselect = is_new and candidate["category"] == CATEGORY_GAME
        visible.append(dict(candidate, new=is_new, preselect=preselect))
    return visible


def count_new(visible):
    """Nombre de nouveautes a annoncer (les outils et desinstallateurs ne comptent pas)."""
    return sum(1 for item in visible if item["new"] and item["category"] not in QUIET_CATEGORIES)


def group_by_category(visible):
    """Pour la fenetre : [(categorie, elements, None)], tries par nom."""
    sections = []
    for category in CATEGORIES:
        items = [item for item in visible if item["category"] == category]
        sections.append((category, sorted(items, key=lambda item: item["name"].lower()), None))
    return sections
