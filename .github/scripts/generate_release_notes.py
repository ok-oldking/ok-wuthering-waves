from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Sequence

import yaml

WARNING_TEXT = "**使用本工具存在封号风险。如果你不清楚自己在做什么，请不要使用。**"
DEFAULT_REPOSITORY = "ok-oldking/ok-wuthering-waves"
# Each row lists a release asset and its Chinese and English descriptions.
DOWNLOAD_ROWS = (
    ("ok-ww-win32-China-setup-{version}-http-update.exe",
     "**国内用户推荐。** 离线安装，无需 Git 和 pip。使用 Mirror 酱（需 CDK）或 GitHub 更新。",
     "China offline installer. Get ZIP updates from MirrorChyan (CDK required) or GitHub without Git or pip."),
    ("ok-ww-win32-Global-setup-{version}-http-update.exe",
     "海外离线安装包，无需 Git 和 pip。通过 GitHub 更新。",
     "**Recommended outside China.** Install offline and get ZIP updates from GitHub without Git or pip."),
    ("ok-ww-win32-China-setup-{version}.exe",
     "传统离线安装包，使用国内 Git 和 pip 源更新。",
     "Classic offline installer for China. Uses Git and pip for updates."),
    ("ok-ww-win32-Global-setup-{version}.exe",
     "同上，代码和依赖从海外源下载。",
     "Classic offline installer. Uses GitHub and PyPI for updates."),
    ("ok-ww-win32-online-setup-{version}.exe",
     "在线安装程序，体积小，安装时选择线路再下载。",
     "Small online installer: pick the region while installing."),
    ("ok-ww-win32-China-full-{tag}.zip",
     "国内便携包，解压后运行 `ok-ww.exe` 或 `ok-ww.cmd`。支持 Mirror 酱（需 CDK）或 GitHub 更新。",
     "China portable package. Extract and run `ok-ww.exe` or `ok-ww.cmd`. "
     "Get updates from MirrorChyan (CDK required) or GitHub."),
    ("ok-ww-win32-Global-full-{tag}.zip",
     "同上，从 GitHub 更新。",
     "Global portable package with GitHub updates."),
    ("ok-ww-win32-*-update.json",
     "软件检查更新时读取，无需下载。",
     "Read by the app when it checks for updates; no need to download."),
)

# Mac packages are optional, so only rows for files that are really in the release are listed.
MAC_ROWS = (
    ("ok-ww-mac-arm64-China-{tag}.dmg",
     "**国内用户推荐。** 首次安装用。使用 Mirror 酱（需 CDK）或 GitHub 更新。",
     "China installer image. Updates from MirrorChyan (CDK required) or GitHub."),
    ("ok-ww-mac-arm64-Global-{tag}.dmg",
     "海外安装包，首次安装用。通过 GitHub 更新。",
     "**Recommended outside China.** Installer image with GitHub updates."),
    ("ok-ww-mac-arm64-China-full-{tag}.zip",
     "与 China DMG 相同的应用，供应用内更新使用，一般无需下载。",
     "The same app as the China DMG, used by in-app updates. Usually no need to download."),
    ("ok-ww-mac-arm64-Global-full-{tag}.zip",
     "与 Global DMG 相同的应用，供应用内更新使用，一般无需下载。",
     "The same app as the Global DMG, used by in-app updates. Usually no need to download."),
)
MAC_NOTES_ZH = (
    "需要 Apple 芯片和 macOS 15 或更高版本。打开 DMG，把 ok-ww 拖到“应用程序”，推出 DMG 后再启动。"
    "应用没有 Apple 签名和公证，首次打开可能被 macOS 拦截。\n\n"
    "Mac 版为实验性功能，可进入游戏、读取日常状态和执行带保护的日常一条龙。仅支持国际服客户端、简体中文、Asia 服、"
    "主显示器 1920×1080 全屏和已有登录状态，运行时游戏须保持在前台。"
    "China 和 Global 只是下载与更新线路，不代表支持的服务器。"
)
MAC_NOTES_EN = (
    "Requires Apple silicon and macOS 15 or newer. Open the DMG, drag ok-ww to Applications and eject the image "
    "before launching. The app is not signed or notarized by Apple, so macOS may block the first launch.\n\n"
    "The Mac version is experimental. It can enter the game, read the daily status and run a guarded Daily Task. "
    "It supports only the global game client in Simplified Chinese on the Asia server, full screen on a 1920×1080 "
    "main display and already signed in. The game must stay in front. "
    "China and Global are download and update routes, not game servers."
)


OK_MANAGER_SECTION = (
    "### 推荐：用 OK-Manager 安装和更新 / Recommended: install and update with OK-Manager\n\n"
    "推荐使用 [OK脚本管家（OK-Manager）](https://github.com/ok-oldking/ok-manager/releases/latest) "
    "下载和管理 ok-ww：一键安装、自动更新，并和其他游戏的日常脚本（如原神的 BetterGI、崩坏：星穹铁道的三月七小助手、绝区零的绝区零一条龙、明日方舟的 MAA）排队依次执行。"
    "安装后在「项目管理」页点击「添加项目」→「内置项目…」，选择 OK-WW 即可。"
    "国内用户也可以从 [Mirror酱](https://mirrorchyan.com/zh/projects?rid=ok-manager) 下载 OK-Manager。\n\n"
    "We recommend [OK-Manager](https://github.com/ok-oldking/ok-manager/releases/latest) for downloading "
    "and managing ok-ww: it installs and updates ok-ww in one click, and queues it with daily scripts "
    "for your other games, such as BetterGI (Genshin Impact), March7thAssistant "
    "(Honkai: Star Rail), ZenlessZoneZero-OneDragon (Zenless Zone Zero) and MAA (Arknights). After installing it, add OK-WW from its built-in projects. "
    "To download ok-ww directly instead, pick a file from the table below."
)


def _download_cell(pattern: str, tag: str, repository: str) -> str:
    """The file name linked to its release download, or a wildcard name without a tag."""
    if not tag or "*" in pattern:
        return "`" + pattern.replace("{version}", "*").replace("{tag}", "*") + "`"
    name = pattern.format(tag=tag, version=_normalize_version_token(tag))
    return f"[`{name}`](https://github.com/{repository}/releases/download/{tag}/{name})"


def build_downloads_section(tag: str, repository: str = DEFAULT_REPOSITORY) -> str:
    """Tables, in Chinese and English, of the release's files and what each is for."""
    zh = ["### 下载哪个文件", "", "| 文件 | 说明 |", "| --- | --- |"]
    en = ["### Which file to download", "", "| File | What it is |", "| --- | --- |"]
    for pattern, zh_text, en_text in DOWNLOAD_ROWS:
        cell = _download_cell(pattern, tag, repository)
        zh.append(f"| {cell} | {zh_text} |")
        en.append(f"| {cell} | {en_text} |")
    return "\n".join(zh) + "\n\n" + "\n".join(en)


def build_mac_section(tag: str, assets: Sequence[str], repository: str = DEFAULT_REPOSITORY) -> str | None:
    """Mac downloads, in Chinese and English, for the files among the release's asset names."""
    rows = [row for row in MAC_ROWS if tag and row[0].format(tag=tag) in assets]
    if not any(row[0].endswith(".dmg") for row in rows):
        return None
    zh = ["### Mac（Apple 芯片，实验性）", "", MAC_NOTES_ZH, "", "| 文件 | 说明 |", "| --- | --- |"]
    en = ["### Mac (Apple Silicon, experimental)", "", MAC_NOTES_EN, "", "| File | What it is |", "| --- | --- |"]
    for pattern, zh_text, en_text in rows:
        cell = _download_cell(pattern, tag, repository)
        zh.append(f"| {cell} | {zh_text} |")
        en.append(f"| {cell} | {en_text} |")
    return "\n".join(zh) + "\n\n" + "\n".join(en)


def build_mirrors_section() -> str:
    path = Path(__file__).resolve().parents[2] / "netdisk_links.yml"
    mirrors = yaml.safe_load(path.read_text(encoding="utf-8"))["mirrors"]
    links = [f"* [{link['label']}]({link['url']}) 免费下载" for link in mirrors]
    return "### 其他下载源 / Other download sources\n\n" + "\n".join(links)


INSTALL_FROM_SOURCE_SECTION = (
    "### Install from source\n\n"
    "See the [source installation guide]"
    "(https://github.com/ok-oldking/ok-wuthering-waves/blob/master/docs/development/contributing.md)."
)


def _normalize_version_token(token: str) -> str:
    cleaned = token.strip().strip("[]")
    return cleaned[1:] if cleaned.startswith("v") else cleaned


def extract_changelog_section(changelog_text: str, tag: str) -> str | None:
    """Extract the markdown body for a specific version tag from a changelog."""
    target = _normalize_version_token(tag)
    if not target:
        return None

    lines = changelog_text.splitlines()
    capturing = False
    captured: list[str] = []

    for line in lines:
        if line.startswith("## "):
            if capturing:
                break
            rest = line[3:].strip()
            if not rest:
                continue
            token = rest.split(maxsplit=1)[0]
            if _normalize_version_token(token) == target:
                capturing = True
            continue

        if capturing:
            if line.startswith("# "):
                break
            captured.append(line)

    if not capturing:
        return None

    body = "\n".join(captured).strip()
    return body or None


def read_changelog_section(path: Path, tag: str) -> str | None:
    if not path.is_file():
        return None
    return extract_changelog_section(path.read_text(encoding="utf-8"), tag)


def extract_contributors_from_compare_payload(payload: dict) -> list[str]:
    """Extract unique non-bot GitHub logins from a GitHub compare API payload."""
    contributors: list[str] = []
    seen: set[str] = set()

    for commit in payload.get("commits") or []:
        if not isinstance(commit, dict):
            continue
        author = commit.get("author")
        if not isinstance(author, dict):
            continue
        login = (author.get("login") or "").strip()
        if not login or author.get("type") == "Bot" or login.endswith("[bot]"):
            continue
        key = login.casefold()
        if key not in seen:
            seen.add(key)
            contributors.append(login)

    return contributors


def fetch_contributors(
    repo: str,
    start_tag: str,
    end_tag: str,
    token: str = "",
    api_base: str = "https://api.github.com",
) -> list[str]:
    """Fetch unique contributor logins between two tags via the GitHub Compare API."""
    repo = repo.strip()
    start_tag = start_tag.strip()
    end_tag = end_tag.strip()
    if not repo or not start_tag or not end_tag or start_tag == end_tag:
        return []

    base = urllib.parse.quote(start_tag, safe="")
    head = urllib.parse.quote(end_tag, safe="")
    url = f"{api_base.rstrip('/')}/repos/{repo}/compare/{base}...{head}"

    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "ok-wuthering-waves-release-notes",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    if token.strip():
        headers["Authorization"] = f"Bearer {token.strip()}"

    request = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except (urllib.error.URLError, OSError, ValueError) as exc:
        print(f"Warning: failed to fetch contributors from {url}: {exc}", file=sys.stderr)
        return []

    if not isinstance(payload, dict):
        return []
    return extract_contributors_from_compare_payload(payload)


def format_contributors_section(contributors: Sequence[str]) -> str | None:
    """Format a Contributors markdown section with @mentions for GitHub release avatars."""
    mentions: list[str] = []
    seen: set[str] = set()
    for contributor in contributors:
        login = contributor.strip().lstrip("@")
        if not login:
            continue
        key = login.casefold()
        if key not in seen:
            seen.add(key)
            mentions.append(f"@{login}")

    if not mentions:
        return None
    return "### Contributors / 贡献者\n\n" + ", ".join(mentions)


def build_release_notes(
    tag: str,
    en_changelog: Path,
    zh_changelog: Path,
    fallback_changes: str = "",
    start_tag: str = "",
    end_tag: str = "",
    contributors: Sequence[str] = (),
    repository: str = DEFAULT_REPOSITORY,
    assets: Sequence[str] = (),
) -> str:
    """Build GitHub release notes from English and Chinese changelogs."""
    sections: list[str] = [WARNING_TEXT]

    en_notes = read_changelog_section(en_changelog, tag)
    zh_notes = read_changelog_section(zh_changelog, tag)

    if en_notes:
        sections.append(f"### Changelog (English)\n\n{en_notes}")
    if zh_notes:
        sections.append(f"### 更新日志 (中文)\n\n{zh_notes}")

    if not en_notes and not zh_notes and fallback_changes.strip():
        header = "### 更新日志"
        if start_tag or end_tag:
            header = f"### 更新日志 {start_tag} -> {end_tag}".strip()
        sections.append(f"{header}\n\n{fallback_changes.strip()}")

    contributors_section = format_contributors_section(contributors)
    if contributors_section:
        sections.append(contributors_section)

    sections.append(OK_MANAGER_SECTION)
    sections.append(build_downloads_section(tag, repository))
    mac_section = build_mac_section(tag, assets, repository)
    if mac_section:
        sections.append(mac_section)
    sections.append(build_mirrors_section())
    sections.append(INSTALL_FROM_SOURCE_SECTION)
    return "\n\n".join(sections) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Generate GitHub release notes from changelogs.")
    parser.add_argument("--tag", default=os.environ.get("RELEASE_TAG", ""), help="Release tag (e.g. v3.8.4)")
    parser.add_argument("--output", default="release_notes.md", help="Output markdown file path")
    parser.add_argument("--en-changelog", default="CHANGELOG.md", help="Path to English changelog")
    parser.add_argument("--zh-changelog", default="CHANGELOG.zh-CN.md", help="Path to Chinese changelog")
    parser.add_argument("--assets-dir", type=Path, help="Folder with the release files. Mac downloads are listed from it")
    args = parser.parse_args(argv)

    start_tag = os.environ.get("START_TAG", "")
    end_tag = os.environ.get("END_TAG", "") or args.tag
    contributors = fetch_contributors(
        repo=os.environ.get("GITHUB_REPOSITORY", ""),
        start_tag=start_tag,
        end_tag=end_tag,
        token=os.environ.get("GITHUB_TOKEN", ""),
    )

    content = build_release_notes(
        tag=args.tag,
        en_changelog=Path(args.en_changelog),
        zh_changelog=Path(args.zh_changelog),
        fallback_changes=os.environ.get("FALLBACK_CHANGES", ""),
        start_tag=start_tag,
        end_tag=end_tag,
        contributors=contributors,
        repository=os.environ.get("GITHUB_REPOSITORY") or DEFAULT_REPOSITORY,
        assets=[file.name for file in args.assets_dir.iterdir()] if args.assets_dir else (),
    )
    Path(args.output).write_text(content, encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
