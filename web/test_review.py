import csv
import io
import json
import sqlite3
import tempfile
import unittest
from contextlib import closing, redirect_stderr, redirect_stdout
from pathlib import Path
from subprocess import CompletedProcess
from unittest.mock import patch

from review import main
from test_build import ROW, catalog


class CatalogReviewTests(unittest.TestCase):
    def test_publishers_only_requires_state(self):
        errors = io.StringIO()
        with patch("sys.argv", ["review.py", "releases", "--publishers-only"]), \
                redirect_stderr(errors), self.assertRaises(SystemExit) as failure:
            main()
        self.assertEqual(failure.exception.code, 2)
        self.assertIn("--publishers-only requires --publisher-state", errors.getvalue())

    def test_partial_failure_keeps_first_baselines_and_replays_unreported_versions(self):
        crates = "https://crates.io/api/v1/crates/"
        existing, first = crates + "ml-dsa", crates + "slh-dsa"
        rows = [ROW.replace("https://example.org/", repo) for repo in
                ("https://github.com/rustcrypto/signatures", "https://github.com/golang/crypto")]
        with tempfile.TemporaryDirectory() as tmp:
            readme, state = Path(tmp) / "README.md", Path(tmp) / "seen.json"
            readme.write_text(catalog("\n".join(rows)))
            state.write_text(json.dumps({existing: ["0.1"]}))
            argv = ["review.py", "--readme", str(readme), "releases", "--publishers-only",
                    "--publisher-state", str(state)]
            feeds = {existing: {"0.1", "0.2"}, first: {"0.3"}}

            def check():
                output = io.StringIO()
                with patch("sys.argv", argv), redirect_stdout(output), \
                        patch("publisher_channels.published_versions", side_effect=lambda url, parse: feeds[url]):
                    main()
                return list(csv.DictReader(io.StringIO(output.getvalue())))

            with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as failure:
                check()
            self.assertEqual(failure.exception.code, 1)
            self.assertEqual(json.loads(state.read_text()), {existing: ["0.1"], first: ["0.3"]})
            feeds[first].add("0.4")
            feeds["https://proxy.golang.org/golang.org/x/crypto/@v/list"] = {"v0.1.0"}
            additions = [(r["url"], r["tag"]) for r in check() if r["status"] == "newly observed publisher version"]
            self.assertEqual(additions, [(existing, "0.2"), (first, "0.4")])

    def test_one_lookup_per_repo_preserves_backports_and_same_day_prereleases(self):
        first = ROW.replace("https://example.org/", "https://github.com/Owner/Example")
        second = first.replace("Owner/Example", "owner/example/tree/main/submodule")
        source = catalog(first + "\n" + second.replace("2025-09-08", "2025-10-08"))
        source += "\n## Contributing\n\n```markdown\n" + ROW + "\n```\n"
        releases = [
            {"tag_name": tag, "published_at": day + "T00:00:00Z",
             "prerelease": preview, "html_url": "https://example.org/" + tag}
            for tag, day, preview in [
                ("v3", "2025-09-07", False), ("v2.1", "2025-09-09", False),
                ("v4-rc", "2025-09-08", True)]
        ]
        response = CompletedProcess([], 0, "\n".join(map(json.dumps, releases)), "")
        with tempfile.TemporaryDirectory() as tmp:
            readme = Path(tmp) / "README.md"
            readme.write_text(source)
            output = io.StringIO()
            with patch("sys.argv", ["review.py", "--readme", str(readme), "releases"]), \
                    patch("review.subprocess.run", return_value=response) as api, redirect_stdout(output):
                main()
        api.assert_called_once()
        self.assertIn("--paginate", api.call_args.args[0])
        rows = list(csv.DictReader(io.StringIO(output.getvalue())))
        self.assertEqual([(r["tag"], r["status"]) for r in rows],
                         [("v4-rc", "prerelease"), ("v2.1", "release")])

    def test_publisher_state_reports_new_versions_once_and_survives_a_failed_lookup(self):
        with tempfile.TemporaryDirectory() as tmp:
            state = Path(tmp) / "seen.json"
            readme = Path(tmp) / "README.md"
            readme.write_text(catalog(ROW.replace("https://example.org/", "https://github.com/golang/crypto")))
            argv = ["review.py", "--readme", str(readme), "releases", "--publishers-only",
                    "--publisher-state", str(state)]

            def check(feed):
                output = io.StringIO()
                with patch("sys.argv", argv), patch("publisher_channels.subprocess.check_output",
                                                   return_value=feed), redirect_stdout(output):
                    main()
                return list(csv.DictReader(io.StringIO(output.getvalue())))

            self.assertEqual(check("v0.59.0")[0]["status"], "publisher baseline recorded")
            row, = check("v0.60.0\nv0.59.0")
            self.assertEqual((row["status"], row["tag"], row["published"]),
                             ("newly observed publisher version", "v0.60.0", ""))
            saved = state.read_bytes()
            with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                check("")
            self.assertEqual(state.read_bytes(), saved)
            self.assertEqual(check("v0.59.0\nv0.60.0")[0]["status"], "no new publisher versions")

    def test_non_github_archive_discovers_new_series_and_keeps_the_catalog_url(self):
        repo = "https://gitlab.com/gnutls/gnutls"
        archive = "https://www.gnupg.org/ftp/gcrypt/gnutls/"
        with tempfile.TemporaryDirectory() as tmp:
            state = Path(tmp) / "seen.json"
            state.write_text(json.dumps({archive: ["3.8.13"]}))
            readme = Path(tmp) / "README.md"
            readme.write_text(catalog(ROW.replace("https://example.org/", repo)))
            argv = ["review.py", "--readme", str(readme), "releases", "--publisher-state", str(state)]
            pages = {
                archive: '<a href="v3.8">v3.8</a><a href="v3.9/">v3.9</a><a href="w32">w32</a>',
                archive + "v3.8/": '<a href="gnutls-3.8.13.tar.xz">source</a>',
                archive + "v3.9/": '<a href="gnutls-3.9.0.tar.xz">source</a>'
                                    '<a href="gnutls-3.9.1.tar.xz.sig">signature</a>',
            }
            output = io.StringIO()
            with patch("sys.argv", argv), redirect_stdout(output), \
                    patch("publisher_channels.subprocess.check_output", side_effect=lambda cmd, **kw: pages[cmd[-1]]), \
                    patch("review.subprocess.run") as gh:
                main()
            gh.assert_not_called()
            row, = csv.DictReader(io.StringIO(output.getvalue()))
            self.assertEqual((row["repository"], row["tag"], row["url"]), (repo, "3.9.0", archive))

    def test_alignment_preserves_provider_roles_and_observations_without_a_url(self):
        url = "https://github.com/Example/Library"
        with tempfile.TemporaryDirectory() as tmp:
            readme = Path(tmp) / "README.md"
            readme.write_text(catalog(ROW.replace("https://example.org/", url)))
            database = Path(tmp) / "map.sqlite"
            with closing(sqlite3.connect(database)) as db, db:
                db.execute("CREATE TABLE records (stream,local_id,label,repo,repo_role,scope,"
                           "operation,evidence,finding,input,pointer)")
                db.executemany("INSERT INTO records VALUES (?,?,?,?,?,?,?,?,?,?,?)", [
                    ("os", "curl", "curl", url.lower(), "named provider", "one build",
                     "TLS", "handshake", "hybrid", "os", "/0"),
                    ("os", "other", "other", None, None, "", "", "", "", "os", "/1")])
            output = io.StringIO()
            with patch("sys.argv", ["review.py", "--readme", str(readme), "align", str(database)]), \
                    redirect_stdout(output):
                main()
        provider, unlinked = csv.DictReader(io.StringIO(output.getvalue()))
        self.assertEqual((provider["match"], provider["repository_role"], provider["subject"]),
                         ("matched URL", "named provider", "curl"))
        self.assertIn("Fixture (Protocol integrations)", provider["catalog_rows"])
        self.assertEqual((unlinked["match"], unlinked["pointer"]), ("no URL", "/1"))
