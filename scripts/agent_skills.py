#!/usr/bin/env python3
"""The agent skills under skills/, which developers install into their own projects.

Usage: agent_skills.py sync    write each generated reference from its page under docs/
       agent_skills.py check   fail if a skill is stale, malformed or untested; changes nothing

An installed skill cannot read this repository, so it carries copies of the docs pages it needs. The
copies are generated: GENERATED lists them, `sync` writes them and `check` fails when one differs. Edit
the page under docs/, never the copy.

`check` also requires that:
  - each skill has a SKILL.md whose frontmatter meets the Agent Skills format, and is under 500 lines;
  - every relative link in a skill resolves inside that skill, anchors included;
  - every CameraK version a skill names is gradle.properties' VERSION_NAME, and every artifact id is one
    a module publishes;
  - no code block of the integration skill uses 1.x API;
  - the plugin manifests under .claude-plugin/ parse, agree with each other and carry that version;
  - migrate_1x.py rewrites and scans a 1.x fixture as expected, and inspect_project.py stops on what
    CameraK cannot run on and accepts what it can.

Each rule is also run on something it must reject. Standard library only; run with `python3 -I`. Exits 1
on any violation.
"""

from __future__ import annotations

import importlib.util
import json
import posixpath
import re
import sys
from pathlib import Path
from types import ModuleType
from typing import Dict, List, Set

ROOT = Path(__file__).resolve().parent.parent
SKILLS = ROOT / "skills"
DOCS_URL = "https://github.com/Kashif-E/Kamera/blob/main/"
INTEGRATION = "skills/camerak-integration/"
MIGRATION = "skills/camerak-migration/"

# Each generated reference -> the page it copies.
GENERATED: Dict[str, str] = {
    INTEGRATION + "references/installation.md": "docs/getting-started/installation.md",
    INTEGRATION + "references/configuration.md": "docs/getting-started/configuration.md",
    INTEGRATION + "references/camera-capture.md": "docs/guides/camera-capture.md",
    INTEGRATION + "references/video-recording.md": "docs/guides/video-recording.md",
    INTEGRATION + "references/flash-and-torch.md": "docs/guides/flash-and-torch.md",
    INTEGRATION + "references/zoom-control.md": "docs/guides/zoom-control.md",
    INTEGRATION + "references/focus-and-exposure.md": "docs/guides/focus-and-exposure.md",
    INTEGRATION + "references/camera-switching.md": "docs/guides/camera-switching.md",
    INTEGRATION + "references/plugins.md": "docs/guides/plugins.md",
    INTEGRATION + "references/testing.md": "docs/guides/testing.md",
    INTEGRATION + "references/state-holder.md": "docs/api/state-holder.md",
    INTEGRATION + "references/camera-k-screen.md": "docs/api/camera-k-screen.md",
    INTEGRATION + "references/android.md": "docs/examples/android.md",
    INTEGRATION + "references/troubleshooting.md": "docs/troubleshooting.md",
    MIGRATION + "references/migration-guide.md": "docs/migration/2.0.md",
    MIGRATION + "references/installation.md": "docs/getting-started/installation.md",
    MIGRATION + "references/configuration.md": "docs/getting-started/configuration.md",
    MIGRATION + "references/video-recording.md": "docs/guides/video-recording.md",
    MIGRATION + "references/plugins.md": "docs/guides/plugins.md",
    MIGRATION + "references/testing.md": "docs/guides/testing.md",
    MIGRATION + "references/state-holder.md": "docs/api/state-holder.md",
    MIGRATION + "references/camera-k-screen.md": "docs/api/camera-k-screen.md",
}

LINK = re.compile(r"(\]\()([^)\s]+)(\))")
MAX_SKILL_LINES = 500


# ─── Generated references ───────────────────────────────────────────────────────────────────────


def render(target: str, source: str, text: str, generated: Dict[str, str]) -> str:
    """The copy of the page [source] at [target]. A link to a page the same skill also carries points at
    that copy; any other relative link becomes the page's address on GitHub."""
    skill = target.split("references/")[0]
    copies = {page: posixpath.basename(copy) for copy, page in generated.items() if copy.startswith(skill)}

    def relink(match: "re.Match[str]") -> str:
        address = match.group(2)
        if "://" in address or address.startswith(("#", "mailto:")):
            return match.group(0)
        path, hash_mark, anchor = address.partition("#")
        page = posixpath.normpath(posixpath.join(posixpath.dirname(source), path))
        return f"{match.group(1)}{copies.get(page, DOCS_URL + page)}{hash_mark}{anchor}{match.group(3)}"

    note = f"<!-- Generated from {source} by scripts/agent_skills.py sync. Edit that page, not this copy. -->\n\n"
    return note + LINK.sub(relink, text)


def rendered(target: str) -> str:
    source = GENERATED[target]
    return render(target, source, (ROOT / source).read_text(encoding="utf-8"), GENERATED)


def sync() -> int:
    for target in GENERATED:
        path = ROOT / target
        text = rendered(target)
        if not path.is_file() or path.read_text(encoding="utf-8") != text:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
            print(f"wrote {target}")
    return 0


def stale_references() -> List[str]:
    problems = []
    for target in GENERATED:
        path = ROOT / target
        if not path.is_file() or path.read_text(encoding="utf-8") != rendered(target):
            problems.append(f"{target} differs from {GENERATED[target]}; run scripts/agent_skills.py sync")
    return problems


# ─── The skills' own files ──────────────────────────────────────────────────────────────────────


def frontmatter_problems(directory: str, text: str) -> List[str]:
    """The Agent Skills format: a name that is the directory's, and a description of when to use it."""
    block = re.match(r"---\n(.*?)\n---\n", text, re.DOTALL)
    if not block:
        return [f"{directory}/SKILL.md does not open with frontmatter"]
    problems = []
    name = re.search(r"(?m)^name: (\S+)$", block.group(1))
    if not name or name.group(1) != directory:
        problems.append(f"{directory}/SKILL.md: name is not {directory}")
    elif len(directory) > 64 or not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", directory):
        problems.append(f"{directory}: a skill's name is at most 64 lowercase letters, digits and hyphens")
    folded = re.search(r"(?m)^description: >-\n((?:  .*\n?)+)", block.group(1) + "\n")
    description = " ".join(folded.group(1).split()) if folded else ""
    if not 0 < len(description) <= 1024:
        problems.append(f"{directory}/SKILL.md: the description has {len(description)} characters, not 1 to 1024")
    elif "Use it when" not in description:
        problems.append(f"{directory}/SKILL.md: the description does not say when to use the skill")
    if text.count("\n") > MAX_SKILL_LINES:
        problems.append(f"{directory}/SKILL.md is over {MAX_SKILL_LINES} lines; move detail into references/")
    return problems


def anchors(text: str) -> Set[str]:
    """GitHub's ids of the headings in [text], fenced code left out."""
    prose = re.sub(r"(?ms)^```.*?^```", "", text)
    return {
        re.sub(r"[^\w\- ]", "", heading.lower()).strip().replace(" ", "-")
        for heading in re.findall(r"(?m)^#+ +(.+?)\s*$", prose)
    }


def link_problems(files: Dict[str, str]) -> List[str]:
    """Each relative link in the Markdown among [files], one skill's by path from its root, that names no
    file there, or no heading of it. Other tools copy a skill alone, so a link out of it is dead."""
    problems = []
    for name, text in files.items():
        if not name.endswith(".md"):
            continue
        for _, address, _ in LINK.findall(re.sub(r"(?ms)^```.*?^```", "", text)):
            if "://" in address:
                continue
            path, _, anchor = address.partition("#")
            linked = posixpath.normpath(posixpath.join(posixpath.dirname(name), path)) if path else name
            if linked not in files:
                problems.append(f"{name} links {address}, which is not in the skill")
            elif anchor and anchor not in anchors(files[linked]):
                problems.append(f"{name} links {address}, but {linked} has no such heading")
    return problems


NAMED_VERSION = re.compile(
    r"dev\.kashifmehmood:camerak[\w-]*:(\d[\w.-]*)|camerak-version: \"([^\"]+)\"|TARGET_VERSION = \"([^\"]+)\""
    r"|\bcamerak = \"([^\"]+)\""
)


def version_problems(files: Dict[str, str], version: str) -> List[str]:
    return [
        f"{name}:{text.count(chr(10), 0, match.start()) + 1} names CameraK {found}, not {version}"
        for name, text in files.items()
        for match in NAMED_VERSION.finditer(text)
        for found in [next(filter(None, match.groups()))]
        if found != version
    ]


def artifact_problems(files: Dict[str, str], published: Set[str]) -> List[str]:
    return [
        f"{name} names dev.kashifmehmood:{artifact}, which no module publishes"
        for name, text in files.items()
        for artifact in sorted(set(re.findall(r"dev\.kashifmehmood:([a-z][\w-]*)", text)) - published)
    ]


def taught_1x_problems(files: Dict[str, str]) -> List[str]:
    """The code blocks among [files] that use 1.x API, as the migration skill's scanner knows it. Prose may
    name a 1.x symbol, to say that it is gone."""
    script = load(MIGRATION + "scripts/migrate_1x.py")
    return [
        f"{name} teaches 1.x API: {line}"
        for name, text in files.items()
        if name.endswith(".md")
        for block in re.findall(r"(?ms)^```\w*\n(.*?)^```", text)
        for _, _, line in script.scan_text(block)
    ]


def published_artifacts() -> Set[str]:
    """Each module's POM_ARTIFACT_ID, and its per-target ids, which an app may also name."""
    ids = {
        match.group(1)
        for path in ROOT.glob("*/gradle.properties")
        for match in re.finditer(r"(?m)^POM_ARTIFACT_ID=(\S+)$", path.read_text(encoding="utf-8"))
    }
    return ids | {f"{artifact}-{target}" for artifact in ids for target in ("android", "desktop", "iosarm64", "iossimulatorarm64")}


def manifest_problems(marketplace: dict, plugin: dict, version: str) -> List[str]:
    entries = marketplace.get("plugins", [])
    problems = []
    if [entry.get("name") for entry in entries] != [plugin.get("name")]:
        problems.append(".claude-plugin: marketplace.json does not list exactly plugin.json's plugin")
    if [entry.get("source") for entry in entries] != ["./"]:
        problems.append(".claude-plugin/marketplace.json: source is not ./, the directory that holds skills/")
    if plugin.get("version") != version:
        problems.append(f".claude-plugin/plugin.json: version is {plugin.get('version')}, not {version}")
    return problems


# ─── The skills' scripts ────────────────────────────────────────────────────────────────────────


def load(path: str) -> ModuleType:
    spec = importlib.util.spec_from_file_location(Path(path).stem, ROOT / path)
    module = importlib.util.module_from_spec(spec)
    # dataclasses and NamedTuple resolve annotations through sys.modules.
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def migration_script_problems() -> List[str]:
    script = load(MIGRATION + "scripts/migrate_1x.py")
    old, new, version = script.OLD_GROUP, script.NEW_GROUP, script.TARGET_VERSION
    problems = []

    catalog = (
        '[versions]\ncamerak = "1.2"\nshared = "1.2"\n[libraries]\n'
        f'a = {{ module = "{old}:camerak", version.ref = "camerak" }}\n'
        f'b = {{ group = "{old}", name = "ocr_plugin", version = "1.1" }}\n'
        f'c = {{ module = "{old}:qr_scanner_plugin", version.ref = "shared" }}\n'
        f'd = {{ module = "{old}:video_recorder_plugin", version.ref = "camerak" }}\n'
        'e = { module = "org.example:x", version.ref = "shared" }\n'
    )
    moved_catalog = (
        f'[versions]\ncamerak = "{version}"\nshared = "1.2"\n[libraries]\n'
        f'a = {{ module = "{new}:camerak", version.ref = "camerak" }}\n'
        f'b = {{ group = "{new}", name = "camerak-ocr", version = "{version}" }}\n'
        f'c = {{ module = "{new}:camerak-qr-scanner", version.ref = "shared" }}\n'
        f'd = {{ module = "{old}:video_recorder_plugin", version.ref = "camerak" }}\n'
        'e = { module = "org.example:x", version.ref = "shared" }\n'
    )
    rewrites = {
        "gradle/libs.versions.toml": (catalog, moved_catalog),
        "app/build.gradle.kts": (
            f'"{old}:image_saver_plugin-android:1.0"\n"{old}:camerak:$v"\n"{old}:camerak-iosx64:1.0"\n',
            f'"{new}:camerak-media-saver-android:{version}"\n"{new}:camerak:$v"\n"{old}:camerak-iosx64:1.0"\n',
        ),
        "A.kt": (
            "import com.kashif.imagesaverplugin.ImageSaverPlugin\r\nimport com.kashif.cameraK.state.CameraKState\r\n",
            "import dev.kashifmehmood.camerak.mediasaver.MediaSaverPlugin\r\n"
            "import dev.kashifmehmood.camerak.state.CameraKState\r\n",
        ),
        # An app's own type of the same name, in a file that does not import the saver.
        "B.kt": ("class ImageSaverPlugin\n", "class ImageSaverPlugin\n"),
    }
    for name, (before, expected) in rewrites.items():
        found = script.rewrite_text(name, before)
        if found != expected:
            problems.append(f"migrate_1x.py rewrites the fixture {name} to {found!r}")
        elif script.rewrite_text(name, found) != found:
            problems.append(f"migrate_1x.py rewrites the fixture {name} again on a second run")
    if len(script.unmoved_versions("gradle/libs.versions.toml", moved_catalog)) != 1:
        problems.append("migrate_1x.py does not report exactly the version key another library shares")

    leftovers = {
        "val s by rememberCameraKState(config)": "3",
        "is CameraKState.Initializing -> Unit": "4",
        "controller.takePictureToFile()": "5",
        "text = state.uiState.zoomLevel": "6",
        "directory = Directory.PICTURES,": "9",
        "scanner.getQrCodeFlow().collect { }": "10",
        "val p = providePermissions()": "11",
        "config = CameraConfiguration(": "13",
        f'implementation("{old}:video_recorder_plugin:1.2")': "8",
    }
    for line, section in leftovers.items():
        found = [rule.section for _, rule, _ in script.scan_text(line)]
        if found != [section]:
            problems.append(f"migrate_1x.py scans {line!r} as section {found}, not {section}")
    current = (ROOT / INTEGRATION / "assets/kotlin/commonMain/CameraFeature.kt").read_text(encoding="utf-8")
    for number, _, line in script.scan_text(current):
        problems.append(f"migrate_1x.py reports the 2.0 template, line {number}: {line}")
    return problems


def inspection_script_problems() -> List[str]:
    script = load(INTEGRATION + "scripts/inspect_project.py")
    good = {
        "settings.gradle.kts": "",
        "gradle/libs.versions.toml": '[versions]\nkotlin = "2.4.10"\n[plugins]\n'
        'kmp = { id = "org.jetbrains.kotlin.multiplatform", version.ref = "kotlin" }\n'
        'compose = { id = "org.jetbrains.compose", version = "1.11.1" }\n',
        "app/build.gradle.kts": 'androidTarget()\njvm("desktop")\niosArm64()\nminSdk = 24\ncompileSdk = 36\n'
        '"org.bytedeco:ffmpeg:1"\n"net.java.dev.jna:jna:5"\n"org.jetbrains.kotlinx:kotlinx-coroutines-swing:1"\n',
        "iosApp/Info.plist": "<key>NSCameraUsageDescription</key>",
        "iosApp/project.pbxproj": "IPHONEOS_DEPLOYMENT_TARGET = 16.0;",
    }
    problems = [f"inspect_project.py reports a ready project: {text}" for kind, text in script.inspect(good) if kind != "FACT"]
    broken = {
        "Kotlin": ("gradle/libs.versions.toml", '"2.4.10"', '"2.2.21"'),
        "Compose": ("gradle/libs.versions.toml", '"1.11.1"', '"1.9.3"'),
        "minSdk": ("app/build.gradle.kts", "minSdk = 24", "minSdk = 21"),
        "compileSdk": ("app/build.gradle.kts", "compileSdk = 36", "compileSdk = 35"),
        "iosX64": ("app/build.gradle.kts", "iosArm64()", "iosArm64()\niosX64()"),
        "iOS deployment target": ("iosApp/project.pbxproj", "16.0", "15.4"),
        "CameraK 1.x": ("app/build.gradle.kts", "minSdk", "// com.kashif.cameraK\nminSdk"),
    }
    without_ios = {name: text for name, text in good.items() if not name.startswith("iosApp/")}
    without_ios["app/build.gradle.kts"] = good["app/build.gradle.kts"].replace("iosArm64()\n", "")
    without_ios["gradle/libs.versions.toml"] = good["gradle/libs.versions.toml"].replace("2.4.10", "2.3.20")
    problems += [f"inspect_project.py reports a JVM project on Kotlin 2.3: {text}" for kind, text in script.inspect(without_ios) if kind != "FACT"]
    for topic, (name, before, after) in broken.items():
        findings = script.inspect({**good, name: good[name].replace(before, after)})
        if [text.startswith(topic) for kind, text in findings if kind == "STOP"] != [True]:
            problems.append(f"inspect_project.py does not stop on {topic} alone: {findings}")
    return problems


# ─── The check ──────────────────────────────────────────────────────────────────────────────────


def rule_problems() -> List[str]:
    """Rules above that accept what they must reject, or reject what they must accept."""
    problems = []
    good = "---\nname: a-skill\ndescription: >-\n  Does a thing.\n  Use it when asked.\n---\n"
    if frontmatter_problems("a-skill", good):
        problems.append("the frontmatter rule rejects a valid skill")
    for bad in (good.replace("a-skill", "other"), good.replace("Use it when", "For"), "# No frontmatter\n"):
        if not frontmatter_problems("a-skill", bad):
            problems.append(f"the frontmatter rule accepts {bad!r}")
    files = {"SKILL.md": "[a](references/a.md#a-heading)", "references/a.md": "# A heading\n"}
    if link_problems(files):
        problems.append("the link rule rejects a link that resolves")
    for bad in ("[a](references/b.md)", "[a](references/a.md#gone)", "[a](../other/SKILL.md)"):
        if not link_problems({**files, "SKILL.md": bad}):
            problems.append(f"the link rule accepts {bad}")
    if version_problems({"a": '"dev.kashifmehmood:camerak:2.0.0"'}, "2.0.0") or not version_problems(
        {"a": '"dev.kashifmehmood:camerak-ocr:2.0.0"'}, "2.1.0"
    ):
        problems.append("the version rule misjudges a coordinate")
    if artifact_problems({"a": "dev.kashifmehmood:camerak"}, {"camerak"}) or not artifact_problems(
        {"a": "dev.kashifmehmood:ocr_plugin"}, {"camerak"}
    ):
        problems.append("the artifact rule misjudges a coordinate")
    fence = "```kotlin\n{}\n```\n"
    if taught_1x_problems({"a.md": "`takePictureToFile` is gone\n" + fence.format("holder.capture()")}) or not (
        taught_1x_problems({"a.md": fence.format("controller.takePictureToFile()")})
    ):
        problems.append("the 1.x rule misjudges a code block")
    copy = render("s/references/a.md", "docs/x/a.md", "[b](../y/b.md#h) [c](c.md) [d](#e)", {"s/references/b.md": "docs/y/b.md"})
    if not copy.endswith(f"[b](b.md#h) [c]({DOCS_URL}docs/x/c.md) [d](#e)"):
        problems.append(f"render writes the wrong links: {copy}")
    return problems


def check() -> int:
    properties = (ROOT / "gradle.properties").read_text(encoding="utf-8")
    version = re.search(r"(?m)^VERSION_NAME=(\S+)$", properties).group(1)
    problems = rule_problems() + stale_references()

    artifacts = published_artifacts()
    directories = sorted(path for path in SKILLS.iterdir() if path.is_dir())
    if len(directories) < 2:
        problems.append(f"found {len(directories)} skills under skills/")
    for directory in directories:
        files = {
            path.relative_to(directory).as_posix(): path.read_text(encoding="utf-8")
            for path in sorted(directory.rglob("*"))
            if path.is_file() and "__pycache__" not in path.parts
        }
        problems += frontmatter_problems(directory.name, files.get("SKILL.md", ""))
        problems += [f"skills/{directory.name}/{problem}" for problem in link_problems(files)]
        problems += [f"skills/{directory.name}/{problem}" for problem in version_problems(files, version)]
        problems += [f"skills/{directory.name}/{problem}" for problem in artifact_problems(files, artifacts)]
        if f"skills/{directory.name}/" == INTEGRATION:
            problems += [f"{INTEGRATION}{problem}" for problem in taught_1x_problems(files)]

    manifests = [json.loads((ROOT / ".claude-plugin" / name).read_text(encoding="utf-8")) for name in ("marketplace.json", "plugin.json")]
    problems += manifest_problems(*manifests, version)
    problems += migration_script_problems() + inspection_script_problems()
    for problem in problems:
        print(problem)
    if not problems:
        print(f"{len(directories)} agent skills match the docs and CameraK {version}")
    return 1 if problems else 0


if __name__ == "__main__":
    # Reading a skill's script must not leave a __pycache__ in the skill.
    sys.dont_write_bytecode = True
    commands = {"sync": sync, "check": check}
    if len(sys.argv) != 2 or sys.argv[1] not in commands:
        print(__doc__, file=sys.stderr)
        sys.exit(2)
    sys.exit(commands[sys.argv[1]]())
