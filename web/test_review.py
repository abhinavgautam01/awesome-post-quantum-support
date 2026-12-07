import csv
import io
import json
import sqlite3
import tempfile
import unittest
from contextlib import closing, redirect_stdout
from pathlib import Path
from subprocess import CompletedProcess
from unittest.mock import patch

from review import main
from test_build import ROW, catalog


class CatalogReviewTests(unittest.TestCase):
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
