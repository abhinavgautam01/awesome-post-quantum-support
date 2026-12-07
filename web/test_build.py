import unittest

from build import build_page


def catalog(row):
    intro = """# Fixture catalog

**PRE-RELEASE: Verify upstream.**

A guide to the test ecosystem.

**Last catalog review: 2025-10-09.**
"""
    table = """
| Project | Language / ecosystem | First supporting release | Coverage | Primary sources | Checked |
| --- | --- | --- | --- | --- | --- |
"""
    sections = ("Libraries and runtimes", "Protocol integrations", "Verification tools", "Additional algorithms")
    return intro + "".join(f"\n## {name}\n{table}{row}\n" for name in sections)


ROW = r"| [Fixture](https://example.org/) | C#, F# / SDK | **Unknown** | `A\|B` only | [Notes](notes.md) | 2025-09-08 |"


class SiteBuildTests(unittest.TestCase):
    def test_reads_records_and_notice_without_treating_templates_as_data(self):
        source = catalog(ROW) + "\n## Contributing\n\n```markdown\n" + ROW + "\n```\n"
        result = build_page(source)
        self.assertEqual(result.count('class="record"'), 4)
        self.assertIn("<b>1</b><span>Projects &amp; packages", result)
        self.assertIn('datetime="2025-10-09"', result)
        self.assertIn("PRE-RELEASE: Verify upstream.", result)
        self.assertIn("<code>A|B</code> only", result)
        self.assertIn('<span class="release"><strong>Unknown</strong>', result)
        self.assertIn('<option>F#</option>', result)
        self.assertIn("/blob/main/notes.md", result)
        self.assertEqual(build_page(source.replace("Verify upstream.", "Changed notice.")).count("Changed notice."), 1)

    def test_does_not_silently_publish_a_truncated_or_unverifiable_row(self):
        for broken in (ROW.replace(r"A\|B", "A|B"), ROW.replace("[Notes](notes.md)", "uncited")):
            with self.subTest(broken=broken), self.assertRaisesRegex(ValueError, r"README\.md:\d+"):
                build_page(catalog(broken))

    def test_missing_table_is_reported_instead_of_dropping_a_collection(self):
        with self.assertRaisesRegex(ValueError, "Missing project table.*Protocol integrations"):
            build_page(catalog(ROW).replace("## Protocol integrations", "## Renamed section"))

    def test_scoped_evidence_is_not_a_project_wide_or_inherited_badge(self):
        source = catalog(ROW).replace("[Notes](notes.md)", "[Release](handshake.md)", 1)
        source += SECURITY
        result = build_page(source)
        records, register = result.split('<details class="guide" id="security-evidence">')
        self.assertEqual(records.count('class="record"'), 4)
        self.assertEqual(records.count("Tunnel handshake only"), 1)
        self.assertNotIn("Older parser only", records)
        self.assertIn("Older parser only", register)
        self.assertIn("Tunnel handshake only", register)
        self.assertIn("<option>Protocol-design review</option>", records)
        self.assertNotIn('data-section="security-evidence"', result)

    def test_rejects_missing_and_ambiguous_evidence_targets(self):
        for target, count in (("handshake.md", 0), ("notes.md", 4)):
            with self.subTest(target=target), self.assertRaisesRegex(ValueError, f"matches {count} release records"):
                build_page(catalog(ROW) + SECURITY.replace("handshake.md", target))

    def test_rejects_unsupported_or_unsourced_evidence(self):
        for bad in (SECURITY.replace("Independent code audit", "Gold"),
                    SECURITY.replace("[Report](https://example.org/audit)", "Not provided")):
            with self.subTest(bad=bad), self.assertRaisesRegex(ValueError, "type and a public source"):
                build_page(catalog(ROW) + bad)


SECURITY_HEADER = """
| Component | Evidence type | Version and scope | Reviewer or issuer | Date | Source |
| --- | --- | --- | --- | --- | --- |
"""
SECURITY = f"""
## Security evidence

### Feature-specific evidence
{SECURITY_HEADER}| [Fixture](handshake.md) | Protocol-design review | Tunnel handshake only | A reviewer | 2025 | [Statement](https://example.org/review) |

### Project history
{SECURITY_HEADER}| [Fixture](https://example.org/) | Independent code audit | Older parser only | An auditor | 2019 | [Report](https://example.org/audit) |
"""
