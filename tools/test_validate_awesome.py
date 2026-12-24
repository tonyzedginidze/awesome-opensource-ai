import tempfile
import unittest
from pathlib import Path

import validate_awesome


class ValidateAwesomeTests(unittest.TestCase):
    def parse_entries(self, lines: list[str]):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "README.md"
            path.write_text("\n".join(lines), encoding="utf-8")
            return validate_awesome.parse_entries(path)

    def test_reports_malformed_github_entry(self):
        entries, problems = self.parse_entries(
            ["- [Broken](https://github.com/acme/broken - Description."]
        )

        self.assertEqual(entries, [])
        self.assertEqual([problem.severity for problem in problems], ["error"])
        self.assertEqual(
            problems[0].message, "entry link markup could not be parsed"
        )

    def test_allows_star_badge_in_entry_description(self):
        entries, problems = self.parse_entries(
            [
                "- [Project](https://github.com/acme/project) - Description. "
                "![GitHub stars](https://img.shields.io/github/stars/acme/project?style=social)"
            ]
        )

        self.assertEqual(len(entries), 1)
        self.assertEqual(problems, [])

    def test_allows_markdown_links_in_description(self):
        entries, problems = self.parse_entries(
            [
                "- [OpenRLHF](https://github.com/OpenRLHF/OpenRLHF) - "
                "Ray-based RLHF framework supporting PPO, DPO, and "
                "[SimPO](https://arxiv.org/abs/2405.14734). "
                "![GitHub stars](https://img.shields.io/github/stars/OpenRLHF/OpenRLHF?style=social)"
            ]
        )

        self.assertEqual(len(entries), 1)
        self.assertEqual(problems, [])

    def test_allows_case_mismatched_star_badge(self):
        entries, problems = self.parse_entries(
            [
                "- [LLaMA-Factory](https://github.com/hiyouga/LLaMA-Factory) - "
                "Unified efficient fine-tuning framework for LLMs. "
                "![GitHub stars](https://img.shields.io/github/stars/hiyouga/llama-factory?style=social)"
            ]
        )

        self.assertEqual(len(entries), 1)
        self.assertEqual(problems, [])

    def test_reports_project_link_after_description(self):
        _, problems = self.parse_entries(
            [
                "- [One](https://github.com/acme/one) - Description. "
                "![GitHub stars](https://img.shields.io/github/stars/acme/one?style=social) "
                "+ **[Two](https://github.com/acme/two)** "
                "![GitHub stars](https://img.shields.io/github/stars/acme/two?style=social)"
            ]
        )

        self.assertEqual([problem.severity for problem in problems], ["error"])
        self.assertEqual(
            problems[0].message,
            "entry contains a project link after its description",
        )

    def test_reports_duplicate_repository_across_sections(self):
        entries, problems = self.parse_entries(
            [
                "## First",
                "- [Project](https://github.com/acme/project) - Description. "
                "![GitHub stars](https://img.shields.io/github/stars/acme/project?style=social)",
                "## Second",
                "- [Project again](https://github.com/acme/project/) - Description. "
                "![GitHub stars](https://img.shields.io/github/stars/acme/project?style=social)",
            ]
        )

        duplicate_problems = validate_awesome.validate_duplicates(entries)

        self.assertEqual(problems, [])
        self.assertEqual(
            [problem.severity for problem in duplicate_problems], ["warning"]
        )
        self.assertIn(
            "repo `acme/project` appears multiple times",
            duplicate_problems[0].message,
        )

    def test_reports_moved_or_renamed_repository(self):
        entries, problems = self.parse_entries(
            [
                "## Section",
                "- [Project](https://github.com/old-org/old-name) - Description. "
                "![GitHub stars](https://img.shields.io/github/stars/old-org/old-name?style=social)",
            ]
        )
        self.assertEqual(problems, [])

        remote_problems = validate_awesome.validate_remote_requirements(
            entries,
            {
                "old-org/old-name": {
                    "nameWithOwner": "new-org/new-name",
                    "pushedAt": "2026-12-20T00:00:00Z",
                    "isArchived": False,
                    "isDisabled": False,
                }
            },
            require_recent_push_days=None,
        )

        self.assertEqual([p.severity for p in remote_problems], ["error"])
        self.assertEqual(
            remote_problems[0].message,
            "repo `old-org/old-name` moved to `new-org/new-name` (update link and badge)",
        )

    def test_reports_moved_repository_that_duplicates_existing_entry(self):
        entries, problems = self.parse_entries(
            [
                "## First",
                "- [Old](https://github.com/old-org/tool) - Description. "
                "![GitHub stars](https://img.shields.io/github/stars/old-org/tool?style=social)",
                "## Second",
                "- [New](https://github.com/new-org/tool) - Description. "
                "![GitHub stars](https://img.shields.io/github/stars/new-org/tool?style=social)",
            ]
        )
        self.assertEqual(problems, [])

        remote_problems = validate_awesome.validate_remote_requirements(
            entries,
            {
                "old-org/tool": {
                    "nameWithOwner": "new-org/tool",
                    "pushedAt": "2026-12-20T00:00:00Z",
                    "isArchived": False,
                    "isDisabled": False,
                },
                "new-org/tool": {
                    "nameWithOwner": "new-org/tool",
                    "pushedAt": "2026-12-20T00:00:00Z",
                    "isArchived": False,
                    "isDisabled": False,
                },
            },
            require_recent_push_days=None,
        )

        self.assertEqual([p.severity for p in remote_problems], ["error"])
        self.assertIn(
            "repo `old-org/tool` moved to `new-org/tool`, which is already listed",
            remote_problems[0].message,
        )

    def test_ignores_case_only_name_with_owner_difference(self):
        entries, problems = self.parse_entries(
            [
                "## Section",
                "- [USearch](https://github.com/unum-cloud/usearch) - Description. "
                "![GitHub stars](https://img.shields.io/github/stars/unum-cloud/usearch?style=social)",
            ]
        )
        self.assertEqual(problems, [])

        remote_problems = validate_awesome.validate_remote_requirements(
            entries,
            {
                "unum-cloud/usearch": {
                    "nameWithOwner": "unum-cloud/USearch",
                    "pushedAt": "2026-12-20T00:00:00Z",
                    "isArchived": False,
                    "isDisabled": False,
                }
            },
            require_recent_push_days=None,
        )

        self.assertEqual(remote_problems, [])


if __name__ == "__main__":
    unittest.main()
