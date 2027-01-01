import importlib.util
import tempfile
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
SCRIPT_PATH = ROOT / ".github" / "scripts" / "generate_release_notes.py"

spec = importlib.util.spec_from_file_location("generate_release_notes", SCRIPT_PATH)
assert spec is not None and spec.loader is not None
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


class TestGenerateReleaseNotes(unittest.TestCase):
    def test_extract_changelog_section_matches_tag_variants(self):
        text = (
            "# Changelog\n\n"
            "## v3.8.4 (2026-11-18)\n\n"
            "- Item A\n"
            "- Item B\n\n"
            "## [3.8.3] - 2026-11-15\n"
            "- Item C\n"
        )
        self.assertEqual(mod.extract_changelog_section(text, "v3.8.4"), "- Item A\n- Item B")
        self.assertEqual(mod.extract_changelog_section(text, "3.8.4"), "- Item A\n- Item B")
        self.assertEqual(mod.extract_changelog_section(text, "v3.8.3"), "- Item C")
        self.assertIsNone(mod.extract_changelog_section(text, "v9.9.9"))

    def test_build_release_notes_from_repo_changelogs(self):
        notes = mod.build_release_notes(
            tag="v3.8.4",
            en_changelog=ROOT / "CHANGELOG.md",
            zh_changelog=ROOT / "CHANGELOG.zh-CN.md",
        )
        self.assertIn("### Changelog (English)", notes)
        self.assertIn("Restored cloud browser play at 1080p", notes)
        self.assertIn("### 更新日志 (中文)", notes)
        self.assertIn("恢复 1080p 网页云游戏支持", notes)
        self.assertIn("https://github.com/ok-oldking/ok-manager/releases/latest", notes)
        self.assertLess(notes.index("Recommended: install and update with OK-Manager"),
                        notes.index("### 下载哪个文件"))
        self.assertIn("### 下载哪个文件", notes)
        self.assertIn(
            "[`ok-ww-win32-China-full-v3.8.4.zip`]"
            "(https://github.com/ok-oldking/ok-wuthering-waves/releases/download/v3.8.4/ok-ww-win32-China-full-v3.8.4.zip)",
            notes,
        )
        self.assertIn("### Which file to download", notes)
        for profile in ("China", "Global"):
            for suffix in ("", "-http-update"):
                self.assertIn(f"/v3.8.4/ok-ww-win32-{profile}-setup-3.8.4{suffix}.exe", notes)
        self.assertIn("`ok-ww.exe`", notes)
        self.assertLess(notes.index("### Which file to download"), notes.index("### 其他下载源"))
        self.assertIn("### Install from source", notes)

    def test_netdisk_links_match_readme_and_release_notes(self):
        mirrors = yaml.safe_load((ROOT / "netdisk_links.yml").read_text(encoding="utf-8"))["mirrors"]
        self.assertTrue(mirrors)
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        notes = mod.build_release_notes("v3.8.30", ROOT / "CHANGELOG.md", ROOT / "CHANGELOG.zh-CN.md")
        for mirror in mirrors:
            link = f"[{mirror['label']}]({mirror['url']})"
            self.assertIn(link, readme)
            self.assertIn(link, notes)

    def test_downloads_section_links_each_file_of_the_tag(self):
        section = mod.build_downloads_section("v3.8.24-beta.1", "owner/repo")
        base = "https://github.com/owner/repo/releases/download/v3.8.24-beta.1/"
        # Setups drop the tag's v; full zips keep the tag, as pyappify-action names them.
        for name in (
            "ok-ww-win32-China-setup-3.8.24-beta.1.exe",
            "ok-ww-win32-Global-setup-3.8.24-beta.1.exe",
            "ok-ww-win32-online-setup-3.8.24-beta.1.exe",
            "ok-ww-win32-China-full-v3.8.24-beta.1.zip",
            "ok-ww-win32-Global-full-v3.8.24-beta.1.zip",
        ):
            self.assertEqual(section.count(f"[`{name}`]({base}{name})"), 2, name)
        self.assertIn("| `ok-ww-win32-*-update.json` |", section)

    def test_downloads_section_without_a_tag_shows_file_patterns(self):
        section = mod.build_downloads_section("")
        self.assertIn("| `ok-ww-win32-China-full-*.zip` |", section)
        self.assertNotIn("](https://", section)

    def test_mac_section_links_only_the_release_files(self):
        config = yaml.safe_load((ROOT / "pyappify-macos.yml").read_text(encoding="utf-8"))
        tag, prefix = "v9.9.9", config["name"] + "-mac-arm64"
        # As pyappify's tools/targets.py names them for the profiles and outputs of pyappify-macos.yml.
        self.assertEqual(config["targets"]["mac-arm64"]["outputs"], ["dmg", "zip"])
        names = [name for p in config["profiles"] for name in
                 (f"{prefix}-{p['name']}-{tag}.dmg", f"{prefix}-{p['name']}-full-{tag}.zip")]
        self.assertEqual(len(names), 4)
        indexes = [f"{prefix}-{p['name']}-update.json" for p in config["profiles"]]
        section = mod.build_mac_section(tag, names + indexes)
        base = f"https://github.com/{config['updates']['github']['repo']}/releases/download/{tag}/"
        for name in names:
            self.assertEqual(section.count(f"[`{name}`]({base}{name})"), 2, name)
        self.assertEqual(section.count("](https://"), 8)
        for words in ("国际服", "实验性", "macOS 15", "global game client", "experimental", "not signed"):
            self.assertIn(words, section)

        one = mod.build_mac_section(tag, [n for n in names if "China" in n])
        self.assertEqual(one.count("](https://"), 4)
        self.assertNotIn("Global-", one)

    def test_windows_only_release_has_no_mac_downloads(self):
        windows = ["ok-ww-win32-China-full-v4.0.5.zip", "ok-ww-win32-Global-setup-4.0.5.exe"]
        for assets in ((), windows, ["ok-ww-mac-arm64-China-v4.0.4.dmg"]):
            notes = mod.build_release_notes("v4.0.5", ROOT / "CHANGELOG.md", ROOT / "CHANGELOG.zh-CN.md", assets=assets)
            self.assertNotIn("mac-arm64", notes)
            self.assertNotIn("### Mac", notes)
            self.assertIn("ok-ww-win32-China-full-v4.0.5.zip", notes)

    def test_release_files_folder_adds_the_mac_section(self):
        with tempfile.TemporaryDirectory() as tmp:
            dist, output = Path(tmp) / "dist", Path(tmp) / "notes.md"
            dist.mkdir()
            (dist / "ok-ww-mac-arm64-Global-v9.9.9.dmg").touch()
            mod.main(["--tag", "v9.9.9", "--output", str(output), "--assets-dir", str(dist)])
            notes = output.read_text(encoding="utf-8")
        self.assertEqual(notes.count("/v9.9.9/ok-ww-mac-arm64-Global-v9.9.9.dmg)"), 2)
        self.assertLess(notes.index("### Which file to download"), notes.index("### Mac"))
        self.assertLess(notes.index("### Mac"), notes.index("### 其他下载源"))

    def test_build_release_notes_falls_back_when_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            en_file = tmp_path / "CHANGELOG.md"
            zh_file = tmp_path / "CHANGELOG.zh-CN.md"
            en_file.write_text("# Changelog\n", encoding="utf-8")
            zh_file.write_text("# Changelog\n", encoding="utf-8")

            notes = mod.build_release_notes(
                tag="v9.9.9",
                en_changelog=en_file,
                zh_changelog=zh_file,
                fallback_changes="* Some commit",
                start_tag="v3.8.3",
                end_tag="v3.8.4",
            )
            self.assertIn("### 更新日志 v3.8.3 -> v3.8.4", notes)
            self.assertIn("* Some commit", notes)
            self.assertNotIn("### Changelog (English)", notes)

    def test_extract_contributors_filters_bots_and_deduplicates(self):
        payload = {
            "commits": [
                {"author": {"login": "ok-oldking", "type": "User"}},
                {"author": {"login": "dependabot[bot]", "type": "Bot"}},
                {"author": {"login": "Alice", "type": "User"}},
                {"author": {"login": "alice", "type": "User"}},
                {"author": None},
                {"author": {"login": "github-actions[bot]", "type": "User"}},
            ]
        }
        self.assertEqual(
            mod.extract_contributors_from_compare_payload(payload),
            ["ok-oldking", "Alice"],
        )

    def test_build_release_notes_includes_contributors_section(self):
        notes = mod.build_release_notes(
            tag="v3.8.4",
            en_changelog=ROOT / "CHANGELOG.md",
            zh_changelog=ROOT / "CHANGELOG.zh-CN.md",
            contributors=["ok-oldking", "@alice", "Alice"],
        )
        self.assertIn("### Contributors / 贡献者\n\n@ok-oldking, @alice", notes)
        self.assertLess(
            notes.index("### Contributors / 贡献者"),
            notes.index("### 其他下载源 / Other download sources"),
        )


if __name__ == "__main__":
    unittest.main()
