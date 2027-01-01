import contextlib, json, os, subprocess, sys, tempfile, time, unittest
from unittest import mock

REQUIRE = os.environ.get("WB_REQUIRE_ALL") == "1"   # house convention: a missing dependency fails instead of skipping (none is needed here)

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import audit


def w(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


class AuditTest(unittest.TestCase):
    def test_findings(self):
        with tempfile.TemporaryDirectory() as h:
            w(os.path.join(h, "CLAUDE.md"), "\n".join(["Core.", "@" "rules-extra.md", "@" "missing.md", "`@" "literal.md` is not an import.",
                                               "Use /cascade and /nosuchskill.", "```", "@" "fenced.md /fencedroute", "```", ""]))
            w(os.path.join(h, "rules-extra.md"), "extra\n")
            w(os.path.join(h, "rules", "a.md"), "always\n")
            w(os.path.join(h, "rules", "b.md"), "---\npaths:\n  - src/**\n---\nscoped\n")
            w(os.path.join(h, "skills", "cascade", "SKILL.md"), "---\nname: cascade\n---\n")
            w(os.path.join(h, "agents", "_archive-old", "x.md"), "old persona\n")
            w(os.path.join(h, "settings.json.bak-1"), "{}")
            w(os.path.join(h, "settings.json"), json.dumps({
                "env": {"SOME_API_KEY": "literal-value", "SAFE": "1", "REF_TOKEN": "<YOUR_TOKEN>"},
                "hooks": {"PreToolUse": [{"hooks": [{"type": "command", "command": "python " + os.path.join(h, "nonexistent", "check.py")}]}]}}))
            F = audit.audit(h)
            text = json.dumps(F)
            got = lambda sev, needle: any(f["severity"] == sev and needle in f["finding"] for f in F)
            self.assertTrue(got("HIGH", "archive folder"), text)
            self.assertTrue(got("CRITICAL", "credential-bearing"), text)
            self.assertTrue(got("MEDIUM", "dead @import -> missing.md"), text)
            self.assertFalse(any("literal.md" in f["finding"] or "fenced" in f["finding"] for f in F), "code imports/routes must be ignored")
            self.assertTrue(got("INFO", "path-scoped"), text)
            self.assertTrue(got("LOW", "/nosuchskill"), text)
            self.assertFalse(any("/cascade" in f["finding"] for f in F), "installed skill must not be flagged")
            self.assertTrue(got("HIGH", "hook target missing"), text)
            self.assertTrue(got("HIGH", "env.SOME_API_KEY"), text)
            self.assertFalse(any("REF_TOKEN" in f["finding"] for f in F), "placeholder must not be flagged")
            self.assertNotIn("literal-value", text, "a credential value must never be printed")
            size = next(f for f in F if "always-loaded" in f["finding"])
            self.assertIn("3 files", size["finding"])  # CLAUDE.md + import + unconditional rule; scoped rule excluded


    def test_exec_form_hook_targets_are_checked(self):
        """command plus args (the form the kit's own hooks use): a missing script in args is a dead hook too."""
        with tempfile.TemporaryDirectory() as h:
            real = os.path.join(h, "with space", "ok.py")
            w(real, "pass\n")
            gone = os.path.join(h, "with space", "gone.py")
            w(os.path.join(h, "settings.json"), json.dumps({"hooks": {"PreToolUse": [{"hooks": [
                {"type": "command", "command": "python", "args": ["-S", real]},
                {"type": "command", "command": "python", "args": [gone, "${CLAUDE_PLUGIN_ROOT}/x.py"]}]}]}}))
            missing = [f["finding"] for f in audit.audit(h) if "hook target missing" in f["finding"]]
            self.assertEqual(missing, [f"[PreToolUse] hook target missing: {gone}"])

    # off Windows a backslash is an ordinary letter, so only the slash form names a server there
    NETWORK = ["//server/x", r"\\server\x", r"\??\UNC\server\x", r"\\?\UNC\server\x"] if os.name == "nt" else ["//server/x"]

    @staticmethod
    @contextlib.contextmanager
    def probes(marker):
        """Every path holding `marker` that anything asks the filesystem about; lstat of the marker's own folder excepted."""
        seen = []

        def spy(real, name):
            def call(path, *a, **k):
                if marker in str(path):
                    seen.append((name, str(path)))
                    if marker == "server":
                        raise FileNotFoundError(path)          # never reach for a server, even when the fence is broken
                return real(path, *a, **k)
            return call

        with mock.patch("os.lstat", spy(os.lstat, "lstat")), mock.patch("os.stat", spy(os.stat, "stat")), \
                mock.patch("os.path.exists", spy(os.path.exists, "exists")), mock.patch("os.path.isfile", spy(os.path.isfile, "isfile")), \
                mock.patch("os.path.getmtime", spy(os.path.getmtime, "getmtime")), mock.patch("builtins.open", spy(open, "open")), \
                mock.patch("os.scandir", spy(os.scandir, "scandir")):
            yield seen

    def test_a_network_path_is_never_touched_in_any_spelling(self):
        r"""Asking whether \\server\share exists already sends the user's Windows credentials to that server."""
        with tempfile.TemporaryDirectory() as h:
            w(os.path.join(h, "CLAUDE.md"), "".join(f"@{n}.md\n" for n in self.NETWORK))
            w(os.path.join(h, "rules", "g.md"), "generated from `//server/share/d.py`\n")
            w(os.path.join(h, "settings.json"), json.dumps({"hooks": {"PreToolUse": [{"hooks": [
                *({"type": "command", "command": f'python "{n}.py"'} for n in self.NETWORK),
                *({"type": "command", "command": "python", "args": [f"{n}b.py"]} for n in self.NETWORK)]}]}}))
            with self.probes("server") as touched:
                text = [f["finding"] for f in audit.audit(h)]
            self.assertEqual(touched, [])
            for n in self.NETWORK:
                for name in (f"{n}.py", f"{n}b.py", f"{n}.md"):
                    self.assertTrue(any("not checked" in t and name in t for t in text), (name, text))
            self.assertTrue(any("not checked" in t and "d.py" in t for t in text), text)
            self.assertFalse(any("missing" in t or "dead @import" in t for t in text), "unknown is not the same as absent")

    def test_a_drive_path_outside_home_and_config_is_not_checked(self):
        outside = r"Q:\tools\x.py" if os.name == "nt" else "/nonexistent-root/x.py"
        with tempfile.TemporaryDirectory() as h:
            w(os.path.join(h, "settings.json"), json.dumps({"hooks": {"Stop": [{"hooks": [{"type": "command", "command": "python",
                                                                                          "args": [outside]}]}]}}))
            with self.probes("x.py") as touched:
                text = [f["finding"] for f in audit.audit(h)]
            self.assertEqual(touched, [])
            self.assertTrue(any("not checked" in t for t in text), text)

    def test_a_link_on_the_way_is_not_followed(self):
        """A junction or symlink under the config folder may point anywhere, a server included."""
        with tempfile.TemporaryDirectory() as h:
            w(os.path.join(h, "target", "real.py"), "pass\n")
            w(os.path.join(h, "target", "x.md"), "x\n")
            link = os.path.join(h, "jlink")
            if os.name == "nt":
                import _winapi
                _winapi.CreateJunction(os.path.join(h, "target"), link)
            else:
                os.symlink(os.path.join(h, "target"), link)
            w(os.path.join(h, "CLAUDE.md"), "@jlink/x.md\n")
            w(os.path.join(h, "settings.json"), json.dumps({"hooks": {"Stop": [{"hooks": [
                {"type": "command", "command": "python", "args": [os.path.join(link, "real.py")]}]}]}}))
            with mock.patch("os.readlink", return_value=r"\\server\share"), self.probes("jlink" + os.sep) as touched:
                F = audit.audit(h)
                sf = audit.surface(h)["surface"]
            os.remove(link) if os.name != "nt" else os.rmdir(link)
            self.assertEqual(touched, [])
            text = [f["finding"] for f in F]
            self.assertTrue(any("link, not followed" in t and "real.py" in t for t in text), text)
            self.assertTrue(any("link, not followed" in t and "x.md" in t for t in text), text)
            self.assertEqual(sorted(r["state"] for r in sf["not_checked"]), ["link"])
            self.assertEqual(sf["dead_refs"], [])

    @staticmethod
    def junction(target, link):
        if os.name == "nt":
            import _winapi
            _winapi.CreateJunction(target, link)
        else:
            os.symlink(target, link)

    @staticmethod
    def unlink(link):
        os.rmdir(link) if os.name == "nt" else os.remove(link)

    def test_a_linked_rules_folder_of_a_project_is_not_read(self):
        """A project you did not write can link its rules anywhere, a server included."""
        with tempfile.TemporaryDirectory() as h, tempfile.TemporaryDirectory() as proj, tempfile.TemporaryDirectory() as away:
            w(os.path.join(away, "far.md"), "a rule somewhere else\n")
            w(os.path.join(away, "CLAUDE.md"), "core somewhere else\n")
            os.makedirs(os.path.join(proj, ".claude"))
            link = os.path.join(proj, ".claude", "rules")
            self.junction(away, link)
            try:
                with self.probes("rules" + os.sep) as touched:
                    sf = audit.surface(h, proj)["surface"]
                    audit.audit(h, proj)
            finally:
                self.unlink(link)
            self.assertEqual(touched, [])
            self.assertEqual(sf["bytes"], 0)
            self.assertEqual([r["state"] for r in sf["not_checked"]], ["link"])

    def test_a_config_folder_that_is_itself_a_link_is_audited(self):
        """A dotfiles user's ~/.claude is often a junction: you pointed the audit at it, so it is followed."""
        with tempfile.TemporaryDirectory() as t:
            real, home = os.path.join(t, "dotfiles"), os.path.join(t, "cfg")
            w(os.path.join(real, "CLAUDE.md"), "@extra.md\nUse /plug.\n")
            w(os.path.join(real, "extra.md"), "extra\n")
            w(os.path.join(real, "pl", "skills", "plug", "SKILL.md"), "---\nname: plug\n---\n")
            self.junction(real, home)
            try:
                w(os.path.join(home, "plugins", "installed_plugins.json"),
                  json.dumps({"plugins": {"v@m": [{"installPath": os.path.join(home, "pl")}]}}))
                sf = audit.surface(home)["surface"]
            finally:
                self.unlink(home)
            self.assertEqual((sf["not_checked"], sf["dead_refs"]), ([], []))
            self.assertGreater(sf["bytes"], 20, "CLAUDE.md and its import")

    def test_no_folder_listing_goes_through_a_link(self):
        with tempfile.TemporaryDirectory() as h, tempfile.TemporaryDirectory() as proj, tempfile.TemporaryDirectory() as away:
            w(os.path.join(away, "SKILL.md"), "---\nname: linked\n---\n")
            w(os.path.join(away, "old.bak"), "x")
            w(os.path.join(away, "archive", "deep.md"), "x\n")
            w(os.path.join(h, "CLAUDE.md"), "Use /linked.\n")
            links = [os.path.join(h, "skills", "linked"), os.path.join(h, "rules", "far-a"), os.path.join(h, "far-b"),
                     os.path.join(proj, ".claude", "agents")]
            for link in links:
                os.makedirs(os.path.dirname(link), exist_ok=True)
                self.junction(away, link)
            try:
                seen = []
                with self.probes("linked" + os.sep) as a, self.probes("far-a" + os.sep) as b, self.probes("far-b" + os.sep) as c, \
                        self.probes("agents" + os.sep) as d:
                    F = audit.audit(h, proj)
                    sf = audit.surface(h, proj)["surface"]
                seen = a + b + c + d
                listed = []
                real = os.scandir
                with mock.patch("os.scandir", lambda p=".": listed.append(os.path.normpath(p)) or real(p)):
                    audit.audit(h, proj)
            finally:
                for link in links:
                    self.unlink(link)
            self.assertEqual(seen, [])
            self.assertEqual([x for x in listed if x in links], [], "a link is never listed")
            self.assertFalse(any("away" in f["file"] or "deep" in f["file"] for f in F), F)
            self.assertEqual(sf["dead_refs"], [], "a linked skill folder still gives its name")
            self.assertEqual([(os.path.basename(r["file"]), r["state"]) for r in sf["not_checked"]], [("far-a", "link")])

    def test_a_plugin_whose_skills_folder_is_a_link_is_not_listed(self):
        with tempfile.TemporaryDirectory() as h, tempfile.TemporaryDirectory() as away:
            w(os.path.join(away, "plug", "SKILL.md"), "---\nname: plug\n---\n")
            w(os.path.join(h, "pl", "keep.txt"), "x")
            link = os.path.join(h, "pl", "skills")
            self.junction(away, link)
            try:
                w(os.path.join(h, "plugins", "installed_plugins.json"),
                  json.dumps({"plugins": {"v@m": [{"installPath": os.path.join(h, "pl")}]}}))
                with self.probes(os.path.join("pl", "skills") + os.sep) as touched:
                    names = audit.plugin_names(h)
                with mock.patch("os.scandir", side_effect=AssertionError("a link was listed")):
                    self.assertEqual(list(audit.walk(link, audit.bases(h))), [])
            finally:
                self.unlink(link)
            self.assertEqual(touched, [])
            self.assertEqual(names, {"v"})

    def test_one_helper_lists_every_folder(self):
        with open(audit.__file__, encoding="utf-8") as f:
            source = f.read()
        for banned in ("glob", "os.walk", "rglob", "os.listdir"):
            self.assertNotRegex(source, rf"\b{banned.replace('.', chr(92) + '.')}\b\(|import [^\n]*\bglob\b", banned)
        self.assertEqual(source.count("os.scandir("), 1, "the helper")

    def test_a_project_is_audited_only_when_you_name_it(self):
        with open(os.path.join(os.path.dirname(audit.__file__), "..", "SKILL.md"), encoding="utf-8") as f:
            skill = f.read()
        commands = [line for line in skill.splitlines() if "scripts/audit.py" in line]
        self.assertTrue(commands)
        for line in commands:
            self.assertNotIn("--project", line)

    def test_the_old_path_still_runs_the_audit(self):
        """brain-audit/scripts/audit.py is called by the save driver: it must answer like the real one for one release."""
        old = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "brain-audit", "scripts", "audit.py")
        with tempfile.TemporaryDirectory() as h:
            w(os.path.join(h, "CLAUDE.md"), "Core.\n")
            r = subprocess.run([sys.executable, old, "--home", h, "--surface", "--json"], capture_output=True, text=True, timeout=60)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(json.loads(r.stdout)["surface"]["bytes"], 6)


LONG = "Run the full test suite before every merge and read the failures, never only the summary line."
OTHER = "Keep each change small enough that one reviewer can hold the whole diff in mind at once."


class SurfaceTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.h = os.path.join(self._tmp.name, "home")
        self.proj = os.path.join(self._tmp.name, "proj")
        os.makedirs(self.h)
        os.makedirs(self.proj)
        self.addCleanup(self._tmp.cleanup)

    def sf(self, project=None, **kw):
        r = audit.surface(self.h, project, **kw)
        self.assertEqual(set(r), {"surface", "exit"})
        self.assertEqual(set(r["surface"]), {"bytes", "core_lines", "rules_over_cap", "paths_rules", "duplicates",
                                             "dead_refs", "generated_drift", "hidden_skills", "not_checked"})
        return r

    def settings(self, folder, data, name="settings.json"):
        w(os.path.join(folder, name), json.dumps(data))

    def test_a_clean_surface_exits_zero_and_lists_scoped_rules_as_information(self):
        w(os.path.join(self.h, "CLAUDE.md"), "Short core.\n")
        w(os.path.join(self.h, "rules", "a.md"), "always\n")
        w(os.path.join(self.h, "rules", "b.md"), "---\npaths:\n  - src/**\n---\n" + "scoped line\n" * 300)
        r = self.sf()
        self.assertEqual(r["exit"], 0, r)
        self.assertEqual([os.path.basename(x) for x in r["surface"]["paths_rules"]], ["b.md"])
        self.assertEqual(r["surface"]["rules_over_cap"], [], "a path-scoped rule is not counted against the cap")
        self.assertEqual(r["surface"]["core_lines"], 2)
        self.assertGreater(r["surface"]["bytes"], 0)

    def test_long_files_are_flagged(self):
        w(os.path.join(self.h, "CLAUDE.md"), "line\n" * 250)
        w(os.path.join(self.h, "rules", "long.md"), "rule\n" * 250)
        r = self.sf()
        self.assertEqual(r["exit"], 1)
        self.assertEqual(r["surface"]["core_lines"], 251)
        self.assertEqual([(os.path.basename(x["file"]), x["lines"], x["cap"]) for x in r["surface"]["rules_over_cap"]], [("long.md", 251, 200)])
        self.assertEqual(self.sf(max_lines=300)["exit"], 0, "the cap is an option")

    def test_the_same_line_in_two_places_is_reported_by_location_not_text(self):
        secret_like = "Set the deploy " + "API_TOKEN=" + "abc123" * 4 + " in the shell before the release step."
        w(os.path.join(self.h, "CLAUDE.md"), f"# Core\n- {LONG}\n{secret_like}\nShort line.\n```\n{OTHER}\n{OTHER}\n```\n")
        w(os.path.join(self.h, "rules", "a.md"), f"# Rules\n1. {LONG.upper()}\n{secret_like}\nShort line.\n{OTHER}\n")
        r = self.sf()
        dups = r["surface"]["duplicates"]
        self.assertEqual(len(dups), 2, dups)             # LONG (list marker and case ignored) and the secret-like line; fenced OTHER and short lines are not
        self.assertEqual({d["count"] for d in dups}, {2})
        self.assertEqual(r["exit"], 1)
        text = json.dumps(r)
        self.assertNotIn("abc123" * 4, text, "a duplicate is reported by file:line and digest, never by its text")
        self.assertNotIn("full test suite", text)
        self.assertTrue(all(len(d["id"]) == 8 and all(":" in a for a in d["at"]) for d in dups))
        F = audit.audit(self.h)
        self.assertEqual(sum(1 for f in F if "appears 2 times" in f["finding"]), 2)

    def test_a_line_repeated_inside_one_file_counts(self):
        w(os.path.join(self.h, "CLAUDE.md"), f"{LONG}\nsomething else entirely\n{LONG}\n")
        self.assertEqual([d["count"] for d in self.sf()["surface"]["duplicates"]], [2])

    def test_hidden_skills_include_off_and_user_only_but_not_name_only(self):
        w(os.path.join(self.h, "CLAUDE.md"), "Use /alpha for A, `/beta` for B, /gamma for C, /delta for D, /plug for E.\n"
                                              "```\n/fenced is only an example\n```\n")
        for n in ("alpha", "beta", "gamma", "delta", "fenced"):
            w(os.path.join(self.h, "skills", n, "SKILL.md"), f"---\nname: {n}\n---\n")
        w(os.path.join(self.h, "plugins", "installed_plugins.json"), json.dumps({"plugins": {"vendor@m": [{"installPath": os.path.join(self.h, "pl")}]}}))
        w(os.path.join(self.h, "pl", "skills", "plug", "SKILL.md"), "---\nname: plug\n---\n")
        self.settings(self.h, {"skillOverrides": {"alpha": "off", "beta": "user-invocable-only", "gamma": "name-only",
                                                   "delta": "on", "plug": "off", "fenced": "off"}})
        hidden = {(x["skill"], x["state"]) for x in self.sf()["surface"]["hidden_skills"]}
        self.assertEqual(hidden, {("alpha", "off"), ("beta", "user-invocable-only")})
        r = self.sf()
        self.assertEqual(r["exit"], 1)
        F = audit.audit(self.h)
        self.assertTrue(any(f["severity"] == "MEDIUM" and "/alpha" in f["finding"] and "\"off\"" in f["finding"] for f in F), F)

    def test_a_routed_org_synced_skill_is_not_a_dead_route_and_a_hidden_one_is_reported(self):
        w(os.path.join(self.h, "CLAUDE.md"), "Use /orgdocs for documents and /orghidden for the rest, /nosuchskill for nothing.\n")
        for n in ("orgdocs", "orghidden"):
            w(os.path.join(self.h, "skills", "synced", "org_user", n, "SKILL.md"), f"---\nname: {n}\n---\n")
        w(os.path.join(self.h, "skills", "synced", "org_user", "manifest.json"), "{}")
        self.settings(self.h, {"skillOverrides": {"orghidden": "off"}})
        sf = self.sf()["surface"]
        self.assertEqual({x["ref"] for x in sf["dead_refs"]}, {"/nosuchskill"}, "the org-synced skills are installed skills")
        self.assertEqual([(x["skill"], x["state"]) for x in sf["hidden_skills"]], [("orghidden", "off")])
        F = audit.audit(self.h)
        self.assertFalse(any("/orgdocs" in f["finding"] and "not an installed" in f["finding"] for f in F), F)
        self.assertTrue(any("/orghidden" in f["finding"] and "\"off\"" in f["finding"] for f in F), F)

    def test_a_project_local_setting_hides_a_skill_and_wins_over_the_user_setting(self):
        w(os.path.join(self.proj, "CLAUDE.md"), "Run /ship when the branch is ready.\n")
        w(os.path.join(self.proj, ".claude", "skills", "ship", "SKILL.md"), "---\nname: ship\n---\n")
        self.settings(self.h, {"skillOverrides": {"ship": "off"}})
        self.settings(os.path.join(self.proj, ".claude"), {"skillOverrides": {"ship": "on"}}, "settings.local.json")
        self.assertEqual(self.sf(self.proj)["surface"]["hidden_skills"], [])
        self.settings(os.path.join(self.proj, ".claude"), {"skillOverrides": {"ship": "off"}}, "settings.local.json")
        got = self.sf(self.proj)["surface"]["hidden_skills"]
        self.assertEqual([(x["skill"], x["state"]) for x in got], [("ship", "off")])
        self.assertTrue(got[0]["set_in"].endswith("settings.local.json"))

    def test_dead_imports_and_routes_are_listed(self):
        w(os.path.join(self.h, "CLAUDE.md"), "@" "missing.md\nUse /nosuchskill now.\n")
        refs = {(x["kind"], x["ref"]) for x in self.sf()["surface"]["dead_refs"]}
        self.assertEqual(refs, {("import", "missing.md"), ("route", "/nosuchskill")})

    def test_generated_files_that_are_orphaned_or_stale_are_listed(self):
        w(os.path.join(self.h, "CLAUDE.md"), "<!-- Generated by `make-docs` from `src/list.json` and `src/gone.json`. -->\nBody.\n")
        w(os.path.join(self.h, "src", "list.json"), "{}")
        old = time.time() - 5 * 86400
        os.utime(os.path.join(self.h, "CLAUDE.md"), (old, old))
        got = {(x["source"], x["kind"]) for x in self.sf()["surface"]["generated_drift"]}
        self.assertEqual(got, {("src/list.json", "stale"), ("src/gone.json", "orphan")})

    def test_the_command_line_prints_json_and_exits_with_the_same_code(self):
        w(os.path.join(self.h, "CLAUDE.md"), "Use /nosuchskill now.\n")
        r = subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "audit.py"),
                            "--home", self.h, "--surface", "--json"], capture_output=True, text=True, encoding="utf-8")
        out = json.loads(r.stdout)
        self.assertEqual((r.returncode, out["exit"]), (1, 1))
        self.assertEqual(out["surface"]["dead_refs"][0]["ref"], "/nosuchskill")
        w(os.path.join(self.h, "CLAUDE.md"), "Nothing to flag.\n")
        r = subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "audit.py"),
                            "--home", self.h, "--surface"], capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("Report only", r.stdout)


if __name__ == "__main__":
    unittest.main()
