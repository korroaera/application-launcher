"""Tests de la detection automatique des applis et jeux (v0.5).

Tout se passe dans de faux dossiers temporaires : aucun vrai raccourci, aucun vrai jeu.
"""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import app_scanner as scan  # noqa: E402


class TempTestCase(unittest.TestCase):
    def setUp(self):
        self._folder = tempfile.TemporaryDirectory()
        self.addCleanup(self._folder.cleanup)
        self.base = Path(self._folder.name)

    def touch(self, relative, data=b""):
        path = self.base / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return path


class ClassifyTests(TempTestCase):
    def test_desinstallateur_et_installeur_sont_des_outils(self):
        self.assertEqual(scan.classify("Uninstall Foo", r"C:\Foo\unins000.exe"), scan.CATEGORY_OTHER)
        self.assertEqual(scan.classify("Foo", r"C:\Foo\unins000.exe"), scan.CATEGORY_OTHER)
        self.assertEqual(scan.classify("Setup Foo", r"C:\Temp\foo.exe"), scan.CATEGORY_OTHER)
        self.assertEqual(scan.classify("Foo Updater", r"C:\Foo\foo.exe"), scan.CATEGORY_OTHER)
        self.assertEqual(scan.classify("Foo", r"C:\Foo\CrashReporter.exe"), scan.CATEGORY_OTHER)

    def test_site_web_et_documents_sont_des_outils(self):
        self.assertEqual(scan.classify("Site officiel", url="https://exemple.fr"), scan.CATEGORY_OTHER)
        self.assertEqual(scan.classify("Notes", r"C:\Foo\notes.txt"), scan.CATEGORY_OTHER)
        self.assertEqual(scan.classify("Mes documents", r"C:\Users\moi\Documents"), scan.CATEGORY_OTHER)

    def test_adresse_de_launcher_est_un_jeu(self):
        self.assertEqual(
            scan.classify("Valheim", url="steam://rungameid/892970"), scan.CATEGORY_GAME
        )

    def test_raccourci_sans_cible_connue_est_une_appli(self):
        self.assertEqual(scan.classify("Calculatrice"), scan.CATEGORY_WINDOWS)
        self.assertEqual(scan.classify("Mon Outil"), scan.CATEGORY_APP)

    def test_dossier_de_jeux_donne_un_jeu(self):
        self.assertEqual(scan.classify("Super Jeu", r"G:\Games\Super Jeu\jeu.exe"), scan.CATEGORY_GAME)
        self.assertEqual(
            scan.classify("Hades", r"D:\SteamLibrary\steamapps\common\Hades\hades.exe"), scan.CATEGORY_GAME
        )

    def test_un_launcher_range_dans_un_dossier_de_jeux_reste_un_launcher(self):
        client = r"C:\Riot Games\Riot Client\RiotClientServices.exe"
        self.assertEqual(scan.classify("Riot Client", client), scan.CATEGORY_LAUNCHER)

    def test_appli_ordinaire(self):
        self.assertEqual(
            scan.classify("Notepad++", r"C:\Program Files\Notepad++\notepad++.exe"), scan.CATEGORY_APP
        )

    def test_sous_categories_d_applis(self):
        self.assertEqual(scan.classify("Steam", r"C:\Program Files (x86)\Steam\steam.exe"), scan.CATEGORY_LAUNCHER)
        self.assertEqual(scan.classify("Git Bash", r"C:\Program Files\Git\git-bash.exe"), scan.CATEGORY_DEV)
        self.assertEqual(
            scan.classify("x64 Native Tools Command Prompt for VS 2022", r"C:\Windows\System32\cmd.exe"),
            scan.CATEGORY_DEV,
        )
        self.assertEqual(
            scan.classify("Gestionnaire des taches", r"C:\Windows\System32\taskmgr.exe"), scan.CATEGORY_WINDOWS
        )
        self.assertEqual(scan.classify("Un outil maison", r"C:\Windows\System32\outil.exe"), scan.CATEGORY_WINDOWS)
        self.assertEqual(scan.classify("Brave", r"C:\Program Files\Brave\brave.exe"), scan.CATEGORY_APP)

    def test_nom_sans_numero_de_doublon(self):
        self.assertEqual(scan.base_name("Outil (2)"), "outil")
        self.assertEqual(scan.base_name("Python 3.10 (64-bit)"), "python 3.10 (64-bit)")

    def test_moteur_unity_donne_un_jeu(self):
        self.touch(r"Indie\UnityPlayer.dll")
        exe = self.touch(r"Indie\indie.exe")
        self.assertEqual(scan.classify("Indie", str(exe)), scan.CATEGORY_GAME)
        autre = self.touch(r"Outil\outil.exe")
        self.assertEqual(scan.classify("Outil", str(autre)), scan.CATEGORY_APP)

    def test_moteur_unreal_donne_un_jeu(self):
        self.assertEqual(
            scan.classify("Foo", r"D:\Stuff\Foo\Binaries\Win64\Foo.exe"), scan.CATEGORY_GAME
        )


class ShortcutTests(TempTestCase):
    def test_lire_une_adresse_url_en_utf16(self):
        contenu = "[InternetShortcut]\r\nURL=com.epicgames.launcher://apps/abc?action=launch\r\n".encode("utf-16")
        fichier = self.touch("epic.url", contenu)
        self.assertEqual(scan.read_url_file(fichier), "com.epicgames.launcher://apps/abc?action=launch")
        self.assertEqual(scan.classify("Alien", url=scan.read_url_file(fichier)), scan.CATEGORY_GAME)

    def test_lire_une_adresse_url(self):
        fichier = self.touch("jeu.url", b"[InternetShortcut]\r\nURL=steam://rungameid/1\r\n")
        self.assertEqual(scan.read_url_file(fichier), "steam://rungameid/1")
        self.assertEqual(scan.read_url_file(self.base / "absent.url"), "")

    def test_dossiers_a_lire(self):
        programmes = self.base / "PD" / "Microsoft" / "Windows" / "Start Menu" / "Programs"
        programmes.mkdir(parents=True)
        bureau = self.base / "UP" / "Desktop"
        bureau.mkdir(parents=True)
        env = {
            "ProgramData": str(self.base / "PD"),
            "APPDATA": str(self.base / "AD"),  # n'existe pas : ignore
            "USERPROFILE": str(self.base / "UP"),
            "OneDrive": str(self.base / "UP"),  # meme dossier : pas de doublon
        }
        self.assertEqual(
            scan.shortcut_locations(env),
            [(programmes, scan.SOURCE_START_MENU), (bureau, scan.SOURCE_DESKTOP)],
        )

    def test_lister_les_raccourcis(self):
        self.touch(r"Menu\A.lnk")
        self.touch(r"Menu\Sous\B.URL")
        self.touch(r"Menu\lisez-moi.txt")
        trouves = scan.list_shortcuts([(self.base / "Menu", "Menu Demarrer")])
        self.assertEqual(sorted(path.name for path, _ in trouves), ["A.lnk", "B.URL"])
        self.assertTrue(all(source == "Menu Demarrer" for _, source in trouves))

    def test_la_liste_est_limitee_pour_rester_legere(self):
        for numero in range(10):
            self.touch(rf"Menu\{numero}.lnk")
        self.assertEqual(len(scan.list_shortcuts([(self.base / "Menu", "x")], limit=3)), 3)


class ResolveTests(TempTestCase):
    def test_lecture_des_cibles(self):
        appels = []

        def faux_powershell(commande, **options):
            liste = Path(options["env"]["LAUNCHER_LNK_LIST"])
            appels.append((commande, liste.read_text(encoding="utf-8")))
            sortie = "a.lnk\tC:\\x.exe\t--go --vite\nb.lnk\t\t\n"
            return SimpleNamespace(stdout=("\ufeff" + sortie).encode("utf-8"))

        cibles = scan.resolve_shortcuts(["a.lnk", Path("b.lnk")], runner=faux_powershell)
        self.assertEqual(cibles, {"a.lnk": ("C:\\x.exe", "--go --vite"), "b.lnk": ("", "")})
        self.assertEqual(appels[0][0][0], "powershell")
        self.assertEqual(appels[0][1], "a.lnk\nb.lnk")

    def test_le_fichier_temporaire_est_supprime(self):
        vus = []

        def faux_powershell(commande, **options):
            vus.append(options["env"]["LAUNCHER_LNK_LIST"])
            return SimpleNamespace(stdout=b"")

        scan.resolve_shortcuts(["a.lnk"], runner=faux_powershell)
        self.assertFalse(Path(vus[0]).exists())

    def test_pas_de_raccourci_pas_d_appel(self):
        def interdit(*args, **options):
            raise AssertionError("ne doit pas etre appele")

        self.assertEqual(scan.resolve_shortcuts([], runner=interdit), {})

    def test_powershell_absent_ou_trop_lent_ne_bloque_pas(self):
        def absent(*args, **options):
            raise FileNotFoundError("powershell")

        def trop_lent(*args, **options):
            raise subprocess.TimeoutExpired("powershell", 60)

        self.assertEqual(scan.resolve_shortcuts(["a.lnk"], runner=absent), {})
        self.assertEqual(scan.resolve_shortcuts(["a.lnk"], runner=trop_lent), {})


class FindCandidatesTests(TempTestCase):
    def setUp(self):
        super().setUp()
        self.foo = self.touch(r"Apps\Foo\foo.exe", b"x" * 10)
        self.unins = self.touch(r"Apps\Foo\unins000.exe", b"x" * 10)
        self.touch(r"Menu\Foo.lnk")
        self.touch(r"Menu\Uninstall Foo.lnk")
        self.touch(r"Menu\Dup.lnk")
        self.touch(r"Bureau\Dup.lnk")
        self.touch(r"Menu\Casse.lnk")
        self.touch(r"Menu\Application Launcher.lnk")
        self.touch(r"Menu\Valheim.url", b"[InternetShortcut]\nURL=steam://rungameid/892970\n")
        self.touch(r"Menu\Site.url", b"[InternetShortcut]\nURL=https://exemple.fr\n")
        self.places = [(self.base / "Menu", scan.SOURCE_START_MENU), (self.base / "Bureau", scan.SOURCE_DESKTOP)]

    def resolver(self, paths):
        cibles = {
            str(self.base / "Menu" / "Foo.lnk"): (str(self.foo), ""),
            str(self.base / "Menu" / "Uninstall Foo.lnk"): (str(self.unins), ""),
            str(self.base / "Menu" / "Dup.lnk"): (str(self.foo), "--mode=a"),
            str(self.base / "Bureau" / "Dup.lnk"): (str(self.foo), "--mode=a"),
            str(self.base / "Menu" / "Casse.lnk"): (str(self.base / "disparu.exe"), ""),
            str(self.base / "Menu" / "Application Launcher.lnk"): (str(self.foo), ""),
        }
        return {chemin: cibles[chemin] for chemin in map(str, paths) if chemin in cibles}

    def trouver(self, roots=()):
        return scan.find_candidates(resolver=self.resolver, places=self.places, game_roots=list(roots))

    def test_classement_des_raccourcis(self):
        par_nom = {c["name"]: c for c in self.trouver()}
        self.assertEqual(par_nom["Foo"]["category"], scan.CATEGORY_APP)
        self.assertEqual(par_nom["Foo"]["source"], scan.SOURCE_START_MENU)
        self.assertEqual(par_nom["Foo"]["path"], str(self.base / "Menu" / "Foo.lnk"))
        self.assertEqual(par_nom["Uninstall Foo"]["category"], scan.CATEGORY_OTHER)
        self.assertEqual(par_nom["Valheim"]["category"], scan.CATEGORY_GAME)
        self.assertEqual(par_nom["Valheim"]["path"], "steam://rungameid/892970")
        self.assertEqual(par_nom["Site"]["category"], scan.CATEGORY_OTHER)

    def test_raccourcis_casses_et_appli_elle_meme_sont_ignores(self):
        noms = [c["name"] for c in self.trouver()]
        self.assertNotIn("Casse", noms)
        self.assertNotIn("Application Launcher", noms)

    def test_un_raccourci_present_a_deux_endroits_n_est_propose_qu_une_fois(self):
        noms = [c["name"] for c in self.trouver()]
        self.assertEqual(noms.count("Dup"), 1)

    def test_dossiers_de_jeux(self):
        self.touch(r"Games\Jeu A\jeua.exe", b"x" * 500)
        self.touch(r"Games\Jeu A\jeua_crash_handler.exe", b"x" * 900)
        self.touch(r"Games\Jeu A\Redist\vcredist.exe", b"x" * 900)
        self.touch(r"Games\Jeu B\readme.txt")
        trouves = [c for c in self.trouver([self.base / "Games"]) if c["source"] == scan.SOURCE_GAME_FOLDER]
        self.assertEqual([c["name"] for c in trouves], ["Jeu A"])
        self.assertEqual(trouves[0]["path"], str(self.base / "Games" / "Jeu A" / "jeua.exe"))
        self.assertEqual(trouves[0]["category"], scan.CATEGORY_GAME)

    def test_un_jeu_deja_vu_par_son_raccourci_n_est_pas_propose_deux_fois(self):
        exe = self.touch(r"Games\Jeu C\jeuc.exe", b"x" * 100)
        self.touch(r"Menu\Jeu C.lnk")
        self.resolver_extra = {str(self.base / "Menu" / "Jeu C.lnk"): (str(exe), "")}
        base_resolver = self.resolver

        def resolver(paths):
            resultat = base_resolver(paths)
            resultat.update(self.resolver_extra)
            return resultat

        trouves = scan.find_candidates(
            resolver=resolver, places=self.places, game_roots=[self.base / "Games"]
        )
        self.assertEqual([c["name"] for c in trouves].count("Jeu C"), 1)

    def test_roots_de_jeux_generiques(self):
        self.touch(r"Games\x.txt")
        racines = scan.find_game_roots([str(self.base) + "\\"])
        self.assertEqual(racines, [self.base / "Games"])


class StateAndFilterTests(TempTestCase):
    def jeu(self, nom="Jeu", chemin=r"C:\Jeux\jeu.exe", categorie=scan.CATEGORY_GAME, cible="", args_cible=""):
        return scan.make_candidate(nom, chemin, "Test", categorie, f"id:{chemin.lower()}", cible, args_cible)

    def test_memoire_aller_retour(self):
        fichier = self.base / "etat" / "scan_state.json"
        scan.save_state({"ignored": {"b", "a"}, "seen": {"c"}}, fichier)
        self.assertEqual(scan.load_state(fichier), {"ignored": {"a", "b"}, "seen": {"c"}})
        self.assertFalse(fichier.with_name("scan_state.json.tmp").exists())

    def test_memoire_absente_ou_abimee_est_vide(self):
        vide = {"ignored": set(), "seen": set()}
        self.assertEqual(scan.load_state(self.base / "rien.json"), vide)
        abime = self.touch("abime.json", b"{pas du json")
        self.assertEqual(scan.load_state(abime), vide)
        mauvais = self.touch("mauvais.json", json.dumps({"seen": "texte", "ignored": [1, "ok"]}).encode())
        self.assertEqual(scan.load_state(mauvais), {"ignored": {"ok"}, "seen": set()})

    def test_ce_qui_est_deja_dans_la_liste_n_est_pas_propose(self):
        vide = {"ignored": set(), "seen": set()}
        jeu = self.jeu()
        connu = {(jeu["path"].lower(), "")}
        self.assertEqual(scan.visible_candidates([jeu], connu, vide), [])

    def test_cible_deja_dans_la_liste_n_est_pas_proposee(self):
        vide = {"ignored": set(), "seen": set()}
        jeu = self.jeu(chemin=r"C:\Menu\Riot.lnk", cible=r"C:\Riot\client.exe", args_cible="--launch-product=valorant")
        connu = {(r"c:\riot\client.exe", "--launch-product=valorant")}
        self.assertEqual(scan.visible_candidates([jeu], connu, vide), [])

    def test_les_ignores_ne_reviennent_pas(self):
        jeu = self.jeu()
        etat = {"ignored": {scan.scan_key(jeu)}, "seen": set()}
        self.assertEqual(scan.visible_candidates([jeu], set(), etat), [])

    def test_nouveau_et_preselection(self):
        jeu = self.jeu("Jeu", r"C:\Jeux\jeu.exe", scan.CATEGORY_GAME)
        appli = self.jeu("Appli", r"C:\Apps\appli.exe", scan.CATEGORY_APP)
        vu = self.jeu("Vu", r"C:\Jeux\vu.exe", scan.CATEGORY_GAME)
        etat = {"ignored": set(), "seen": {scan.scan_key(vu)}}
        visibles = {v["name"]: v for v in scan.visible_candidates([jeu, appli, vu], set(), etat)}
        self.assertTrue(visibles["Jeu"]["new"] and visibles["Jeu"]["preselect"])
        self.assertTrue(visibles["Appli"]["new"] and not visibles["Appli"]["preselect"])
        self.assertFalse(visibles["Vu"]["new"] or visibles["Vu"]["preselect"])

    def test_les_outils_ne_comptent_pas_dans_les_nouveautes(self):
        outil = self.jeu("Outil", r"C:\x\outil.exe", scan.CATEGORY_OTHER)
        jeu = self.jeu("Jeu", r"C:\x\jeu.exe", scan.CATEGORY_GAME)
        visibles = scan.visible_candidates([outil, jeu], set(), {"ignored": set(), "seen": set()})
        self.assertEqual(scan.count_new(visibles), 1)

    def test_outils_windows_et_autres_ne_comptent_pas_mais_le_developpement_oui(self):
        windows = self.jeu("Panneau", r"C:\x\p.exe", scan.CATEGORY_WINDOWS)
        dev = self.jeu("Git", r"C:\x\g.exe", scan.CATEGORY_DEV)
        visibles = scan.visible_candidates([windows, dev], set(), {"ignored": set(), "seen": set()})
        self.assertEqual(scan.count_new(visibles), 1)

    def test_sections_par_categorie_triees_par_nom(self):
        b = self.jeu("b jeu", r"C:\b.exe", scan.CATEGORY_GAME)
        a = self.jeu("A jeu", r"C:\a.exe", scan.CATEGORY_GAME)
        appli = self.jeu("Appli", r"C:\c.exe", scan.CATEGORY_APP)
        sections = scan.group_by_category([b, appli, a])
        self.assertEqual([s[0] for s in sections], list(scan.CATEGORIES))
        self.assertEqual([j["name"] for j in sections[0][1]], ["A jeu", "b jeu"])
        self.assertEqual([j["name"] for j in sections[2][1]], ["Appli"])
        self.assertEqual(sections[1][1], [])
        self.assertEqual(sections[5][1], [])


if __name__ == "__main__":
    unittest.main()
