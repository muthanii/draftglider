"""Tests for the skill's bundled scripts. Standard library only: python3 -m unittest discover -s tests -v"""
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
import urllib.error
import urllib.parse
import warnings

warnings.simplefilter("ignore", ResourceWarning)  # the scripts open files without closing them; harmless

SCRIPTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "plugins", "draftglider", "skills",
                       "draftglider", "scripts")


def script(name):
    return os.path.join(SCRIPTS, name)


def load(name):
    spec = importlib.util.spec_from_file_location(name, script(name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def host(url):
    return urllib.parse.urlsplit(url).hostname


def run(*args, cwd=None):
    return subprocess.run([sys.executable, *args], capture_output=True, text=True, cwd=cwd)


class Tmp(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = self._tmp.name

    def tearDown(self):
        self._tmp.cleanup()

    def write(self, name, text):
        path = os.path.join(self.dir, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        return path


class LogTablesToCsv(Tmp):
    def tables(self, md):
        log = self.write("log.md", md)
        out = os.path.join(self.dir, "data")
        r = run(script("log_tables_to_csv.py"), log, "--out", out)
        self.assertEqual(r.returncode, 0, r.stderr)
        files = sorted(os.listdir(out)) if os.path.isdir(out) else []
        return {f: open(os.path.join(out, f), encoding="utf-8").read() for f in files}

    def test_short_separators(self):
        got = self.tables("## One\n| a | b |\n|-|-|\n| 1 | 2 |\n\n## Two\n| c | d |\n|:-:|--|\n| 3 | 4 |\n")
        self.assertEqual(got, {"one.csv": "a,b\n1,2\n", "two.csv": "c,d\n3,4\n"})

    def test_long_separator_no_edge_pipes_and_escaped_pipe(self):
        got = self.tables("## Res\nPlanner | Gain\n:--- | ---:\nOurs | -3.3\n\n| x \\| y | z |\n|---|---|\n| 1 | 2 |\n")
        self.assertEqual(got["res.csv"], "Planner,Gain\nOurs,-3.3\n")
        self.assertEqual(got["res_2.csv"], "x | y,z\n1,2\n")

    def test_all_dash_data_row_is_kept(self):
        got = self.tables("## T\n| a | b |\n|---|---|\n| - | - |\n| 1 | 2 |\n")
        self.assertEqual(got["t.csv"], "a,b\n-,-\n1,2\n")

    def test_formulas_are_neutralized_numbers_are_not(self):
        got = self.tables("## F\n| a | b |\n|---|---|\n| =HYPERLINK(\"http://x\") | @SUM(A1) |\n"
                          "| +cmd(1) | -2+3+cmd\\|' /C calc'!A0 |\n| -0.5 | +1e-3 |\n| -3.3% | - |\n")
        self.assertEqual(got["f.csv"], "a,b\n\"'=HYPERLINK(\"\"http://x\"\")\",'@SUM(A1)\n"
                                       "'+cmd(1),'-2+3+cmd|' /C calc'!A0\n-0.5,+1e-3\n-3.3%,-\n")

    def test_rule_and_list_are_not_tables(self):
        self.assertEqual(self.tables("Intro | text\n---\n- item\n"), {})


class CheckNumbers(Tmp):
    def check(self, body, log):
        tex = self.write("paper.tex", "\\documentclass{article}\n\\begin{document}\n" + body + "\n\\end{document}\n")
        src = self.write("inputs/log.md", log)
        return run(script("check_numbers.py"), tex, os.path.dirname(src))

    def test_all_match(self):
        r = self.check("Energy 15.7 kJ vs 16.21 kJ over 1234 s.", "| 15.68 | 16.21 | 1,234 |")
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_invented_number(self):
        r = self.check("We saw 12.5\\% fewer turns.", "| 15.68 |")
        self.assertEqual(r.returncode, 1)
        self.assertIn("12.5", r.stdout)

    def test_missing_paper_is_an_error(self):
        src = self.write("inputs/log.md", "15.68")
        r = run(script("check_numbers.py"), os.path.join(self.dir, "nope.tex"), os.path.dirname(src))
        self.assertEqual(r.returncode, 2)
        self.assertNotIn("All numbers", r.stdout)

    @unittest.skipIf(os.name == "nt" or (hasattr(os, "geteuid") and os.geteuid() == 0),
                     "needs a POSIX user that file permissions apply to (chmod 0 does not block reads on Windows)")
    def test_unreadable_paper_is_an_error(self):
        tex = self.write("paper.tex", "We saw 12.5 fewer turns.")
        os.chmod(tex, 0)
        src = self.write("inputs/log.md", "15.68")
        r = run(script("check_numbers.py"), tex, os.path.dirname(src))
        self.assertEqual(r.returncode, 2)
        self.assertNotIn("All numbers", r.stdout)

    def test_scientific_notation(self):
        self.assertEqual(self.check("Tolerance 5e-4.", "tolerance 0.0005").returncode, 0)
        r = self.check("Tolerance 5e-4 and 2e-6.", "values 0.3 and 0")
        self.assertEqual(r.returncode, 1)
        self.assertIn("5e-4", r.stdout)
        self.assertIn("2e-6", r.stdout)

    def test_explicit_sign_must_match(self):
        r = self.check("A loss of -16.21 and a gain of +9.1.", "| 16.21 | -9.1 |")
        self.assertEqual(r.returncode, 1)
        self.assertIn("-16.21", r.stdout)
        self.assertIn("+9.1", r.stdout)

    def test_unsigned_prose_matches_either_sign(self):
        self.assertEqual(self.check("Energy fell by 3.3\\%.", "| change | -3.3 |").returncode, 0)


class VerifyCitations(Tmp):
    REC = {"title": ["A survey on coverage path planning for robotics"], "issued": {"date-parts": [[2013, 11]]},
           "author": [{"family": "Galceran", "given": "Enric"}], "DOI": "10.1016/j.robot.2013.09.004",
           "abstract": "Coverage planning survey."}

    def setUp(self):
        super().setUp()
        self.vc = load("verify_citations")
        self.vc.time.sleep = lambda s: None
        self.cands = self.write("cands.json", json.dumps([{"title": "A survey on coverage path planning for robotics",
                                                             "author": "Galceran"}]))

    def online(self, rec=None, bibtex="@article{X, title={A survey}, author={Galceran, Enric}, year={2013} }"):
        rec = rec or self.REC

        def get(url, headers=None, retries=3):
            if host(url) == "api.crossref.org":
                return json.dumps({"message": {"items": [rec]}})
            if host(url) == "api.openalex.org":
                return json.dumps({"results": []})
            if host(url) == "api.semanticscholar.org":
                return json.dumps({"data": []})
            return bibtex
        self.vc.http_get = get

    def offline(self):
        def get(url, headers=None, retries=3):
            raise urllib.error.URLError("network down")
        self.vc.http_get = get

    def main(self, *args):
        sys.argv = ["verify_citations.py", self.cands, "--out", self.dir, *args]
        return self.vc.main()

    def pool(self):
        with open(os.path.join(self.dir, "citation_map.json"), encoding="utf-8") as f:
            return json.load(f)

    def test_fetched_bibtex_with_tex_commands_is_replaced(self):
        for bad in ("@article{X, title={A survey \\input{/etc/passwd}}, year={2013} }",
                    "@article{X, title={A survey}, year={2013} }\n@preamble{ \"\\immediate\\write18{id}\" }",
                    "@article{X, title={A survey ^^5cinput{x}}, year={2013} }"):
            self.online(bibtex=bad)
            self.assertFalse(self.main("--cutoff", "2026-12-21"))
            bib = open(os.path.join(self.dir, "refs.bib"), encoding="utf-8").read()
            self.assertNotIn("input", bib)
            self.assertNotIn("write18", bib)
            self.assertNotIn("preamble", bib)
            self.assertIn("@misc{Galceran2013Survey", bib)

    def test_fetched_bibtex_with_accents_is_kept(self):
        self.online(bibtex="@article{X, title={A survey}, author={Galceran, Enric and Carreras, Marc and Pe{\\~n}a, Ana \\& co}, year={2013} }")
        self.assertFalse(self.main("--cutoff", "2026-12-21"))
        bib = open(os.path.join(self.dir, "refs.bib"), encoding="utf-8").read()
        self.assertIn("@article{Galceran2013Survey,", bib)

    def test_manual_entry_escapes_database_text(self):
        rec = {"title": "Planning \\input{/etc/passwd} {x}", "authors": ["Evil}, title={x"], "year": 2013,
               "venue": "J $\\write18$ #1", "doi": "10.1/a}b\\c d", "url": None}
        bib = self.vc.manual_bibtex(rec, "K")
        self.assertNotIn("\\input", bib)
        self.assertNotIn("\\write", bib)
        self.assertIn("title = {Planning \\textbackslash{}input\\{/etc/passwd\\} \\{x\\}}", bib)
        self.assertIn("author = {Evil\\}, title=\\{x}", bib)
        self.assertIn("doi = {10.1/abcd}", bib)
        self.assertIn("url = {https://doi.org/10.1/abcd}", bib)

    def test_verifies(self):
        self.online()
        self.assertFalse(self.main("--cutoff", "2026-12-21"))
        self.assertEqual(list(self.pool()), ["Galceran2013Survey"])

    def test_offline_rerun_keeps_the_pool(self):
        self.online()
        self.main("--cutoff", "2026-12-21")
        bib = open(os.path.join(self.dir, "refs.bib"), encoding="utf-8").read()
        self.offline()
        self.assertEqual(self.main("--cutoff", "2026-12-21"), 2)
        self.assertEqual(list(self.pool()), ["Galceran2013Survey"])
        self.assertEqual(open(os.path.join(self.dir, "refs.bib"), encoding="utf-8").read(), bib)

    def test_one_unreachable_candidate_keeps_its_entry(self):
        self.online()
        self.main("--cutoff", "2026-12-21")
        two = [{"title": "A survey on coverage path planning for robotics", "author": "Galceran"},
               {"title": "Some other paper"}]
        with open(self.cands, "w", encoding="utf-8") as f:
            json.dump(two, f)
        state = {"n": 0}

        def get(url, headers=None, retries=3):  # the first candidate's lookups fail, the second finds nothing
            if host(url) == "doi.org":
                return "@article{X, title={A survey}, year={2013} }"
            state["n"] += 1
            if state["n"] <= 3:
                raise urllib.error.URLError("timeout")
            return json.dumps({"message": {"items": []}} if host(url) == "api.crossref.org" else
                              {"results": []} if host(url) == "api.openalex.org" else {"data": []})
        self.vc.http_get = get
        self.assertFalse(self.main("--cutoff", "2026-12-21"))
        self.assertEqual(list(self.pool()), ["Galceran2013Survey"])

    def test_previous_entry_found_by_doi_first(self):
        old = {"Smith2020Deep": {"title": "Deep coverage planning for robots", "authors": ["Smith, Ann"],
                                 "doi": "10.1/wrong"},
               "Smith2020Deepa": {"title": "Deep coverage planning for robots.", "authors": ["Smith, Ann"],
                                  "doi": "10.1/right"}}
        c = {"title": "Deep coverage planning for robots", "author": "Smith", "doi": "10.1/RIGHT"}
        self.assertEqual(self.vc.find_previous(c, old)[0], "Smith2020Deepa")
        self.assertIsNone(self.vc.find_previous({**c, "doi": "10.1/other"}, old))
        self.assertEqual(self.vc.find_previous({"title": c["title"], "author": "Smith"}, old)[0], "Smith2020Deep")

    def test_kept_entry_keeps_its_key(self):
        self.online()
        self.main("--cutoff", "2026-12-21")
        other = {"title": ["A survey of mowing strategies for lawn robots"], "issued": {"date-parts": [[2013, 5]]},
                 "author": [{"family": "Galceran", "given": "Enric"}], "DOI": "10.1/other",
                 "abstract": "Mowing survey."}
        two = [{"title": "A survey of mowing strategies for lawn robots", "author": "Galceran"},
               {"title": "A survey on coverage path planning for robotics", "author": "Galceran"}]
        with open(self.cands, "w", encoding="utf-8") as f:
            json.dump(two, f)
        state = {"n": 0}

        def get(url, headers=None, retries=3):  # the new paper is checked first, then the old one is unreachable
            if host(url) == "doi.org":
                return "@article{X, title={A survey}, year={2013} }"
            state["n"] += 1
            if state["n"] > 3:
                raise urllib.error.URLError("timeout")
            return json.dumps({"message": {"items": [other]}} if host(url) == "api.crossref.org" else
                              {"results": []} if host(url) == "api.openalex.org" else {"data": []})
        self.vc.http_get = get
        self.assertFalse(self.main("--cutoff", "2026-12-21"))
        pool = self.pool()
        self.assertEqual(sorted(pool), ["Galceran2013Survey", "Galceran2013Surveya"])
        self.assertEqual(pool["Galceran2013Survey"]["doi"], "10.1016/j.robot.2013.09.004")
        self.assertEqual(pool["Galceran2013Surveya"]["doi"], "10.1/other")

    def test_cutoff_must_be_a_date(self):
        self.online()
        with self.assertRaises(SystemExit):
            self.main("--cutoff", "21/12/2026")

    def test_cutoff_rejects_later_papers(self):
        self.online(rec={**self.REC, "issued": {"date-parts": [[2027, 3, 1]]}})
        self.main("--cutoff", "2026-12-21")
        self.assertEqual(self.pool(), {})

    def test_year_added_inside_the_entry(self):
        self.online(bibtex="@article{X, title={A survey}, journal={RAS}}")
        self.main("--cutoff", "2026-12-21")
        bib = open(os.path.join(self.dir, "refs.bib"), encoding="utf-8").read().strip()
        self.assertEqual(bib, "@article{Galceran2013Survey, title={A survey}, journal={RAS}, year={2013} }")

    def test_candidates_must_be_a_list(self):
        with open(self.cands, "w", encoding="utf-8") as f:
            json.dump({"title": "x"}, f)
        self.assertEqual(self.main("--cutoff", "2026-12-21"), 2)


if __name__ == "__main__":
    unittest.main()
