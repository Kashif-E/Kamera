#!/usr/bin/env python3
"""Report what a Gradle project needs before it can use CameraK 2.0. Reads files; changes nothing.

Usage: inspect_project.py [PROJECT_ROOT]

Prints one line per finding:
  FACT   what the project has
  TODO   something CameraK 2.0 needs that was not found
  STOP   something that must change before CameraK 2.0 can work

It reads text and does not run Gradle, so a version set in a convention plugin or computed in a
script can be missed: a TODO says "not found", never "wrong". Exits 0 with no STOP, 1 with one, 2 if
the root is not a Gradle project. Python 3.8 or later, standard library only.
"""

from __future__ import annotations

import os
import re
import sys
from pathlib import Path
from typing import Dict, Iterator, List, Optional, Tuple

SKIPPED_DIRECTORIES = {".git", ".gradle", ".idea", ".kotlin", "build", "node_modules", "Pods", "DerivedData"}
MIN_ANDROID_SDK = 23
MIN_COMPILE_SDK = 36
MIN_IOS = (16, 0)
# CameraK 2.0.0 is built with Kotlin 2.4.10. A compiler reads klibs of its own version or older, and JVM
# classes of one version newer, so a project without iOS targets can stay on 2.3.
MIN_KOTLIN_IOS = (2, 4)
MIN_KOTLIN_JVM = (2, 3)
# The Compose Multiplatform that `camerak` brings. An older plugin would mix two versions.
MIN_COMPOSE = (1, 11)
CAMERAK_2 = "dev.kashifmehmood"
CAMERAK_1 = re.compile(r"kashif-mehmood-km|\bcom\.kashif\.(?:cameraK|qrscannerplugin|ocrPlugin|analyzerPlugin|imagesaverplugin)\b")

Finding = Tuple[str, str]


def project_files(root: Path) -> Iterator[Path]:
    for directory, names, files in os.walk(root):
        names[:] = sorted(name for name in names if name not in SKIPPED_DIRECTORIES)
        for name in sorted(files):
            yield Path(directory) / name


def version_tuple(text: str) -> Tuple[int, ...]:
    return tuple(int(part) for part in re.findall(r"\d+", text)[:2])


def catalog_versions(texts: Dict[str, str]) -> Dict[str, str]:
    """The [versions] entries of every version catalog, by key."""
    versions: Dict[str, str] = {}
    for name, text in texts.items():
        if not name.endswith(".versions.toml"):
            continue
        section = re.search(r"(?ms)^\[versions\](.*?)(?=^\[|\Z)", text)
        for key, value in re.findall(r'(?m)^\s*([\w.-]+)\s*=\s*"([^"]+)"', section.group(1) if section else ""):
            versions.setdefault(key, value)
    return versions


def plugin_version(
    texts: Dict[str, str], versions: Dict[str, str], ids: List[str], artifact: str
) -> Optional[str]:
    """The version of the first of the Gradle plugins [ids] a catalog or a plugins block declares, or of
    the plugin's [artifact] ("group:name") on a buildscript or build-logic classpath."""
    for plugin in ids:
        escaped = re.escape(plugin)
        short = re.escape(plugin.replace("org.jetbrains.kotlin.", "", 1))
        for text in texts.values():
            by_ref = re.search(rf'id\s*=\s*"{escaped}"\s*,\s*version\.ref\s*=\s*"([^"]+)"', text)
            if by_ref and by_ref.group(1) in versions:
                return versions[by_ref.group(1)]
            inline = re.search(
                rf'(?:id\s*=\s*"{escaped}"\s*,\s*version\s*=\s*|'
                rf'id\s*\(?["\']{escaped}["\']\)?\s*version\s*\(?\s*|kotlin\("{short}"\)\s*version\s*\(?\s*)["\']([^"\']+)["\']',
                text,
            )
            if inline:
                return inline.group(1)
    for text in texts.values():
        by_ref = re.search(rf'"{re.escape(artifact)}"\s*,\s*version\.ref\s*=\s*"([^"]+)"', text)
        if by_ref and by_ref.group(1) in versions:
            return versions[by_ref.group(1)]
        inline = re.search(rf'["\']{re.escape(artifact)}:([^"\'$]+)["\']', text)
        if inline:
            return inline.group(1)
    return None


def property_version(properties: str, tool: str) -> Optional[str]:
    found = re.search(rf"(?mi)^{tool}[._-]?version\s*=\s*(\d\S*)", properties)
    return found.group(1) if found else None


def inspect(texts: Dict[str, str]) -> List[Finding]:
    findings: List[Finding] = []

    def add(kind: str, text: str) -> None:
        findings.append((kind, text))

    gradle = {name: text for name, text in texts.items() if name.endswith((".gradle", ".gradle.kts", ".toml"))}
    properties = "\n".join(text for name, text in texts.items() if name.endswith("gradle.properties"))
    build = "\n".join(gradle.values())
    versions = catalog_versions(gradle)

    old = sorted(name for name, text in texts.items() if CAMERAK_1.search(text))
    if old:
        add("STOP", f"CameraK 1.x is in {len(old)} file(s), first {old[0]}: use the camerak-migration skill instead")
    if CAMERAK_2 + ":camerak" in build:
        add("FACT", "CameraK 2.x is already a dependency")

    kotlin_plugins = ["org.jetbrains.kotlin.multiplatform", "org.jetbrains.kotlin.android"]
    kotlin = plugin_version(gradle, versions, kotlin_plugins, "org.jetbrains.kotlin:kotlin-gradle-plugin")
    compose = plugin_version(gradle, versions, ["org.jetbrains.compose"], "org.jetbrains.compose:compose-gradle-plugin")
    # A version kept in gradle.properties and read with `by settings` or providers.gradleProperty.
    kotlin = kotlin or property_version(properties, "kotlin")
    compose = compose or property_version(properties, "compose")
    multiplatform = "org.jetbrains.kotlin.multiplatform" in build or 'kotlin("multiplatform")' in build
    ios = re.findall(r"\bios(?:Arm64|SimulatorArm64|X64)\b", build)
    desktop = re.findall(r"\bjvm\s*\(\s*(?:\"([^\"]+)\")?\s*\)", build)
    add("FACT", "Kotlin Multiplatform project" if multiplatform else "not a Kotlin Multiplatform project")

    needs = [("Kotlin", kotlin, MIN_KOTLIN_IOS if ios else MIN_KOTLIN_JVM)]
    if multiplatform and (compose or "org.jetbrains.compose" in build):
        needs.append(("Compose Multiplatform", compose, MIN_COMPOSE))
    for label, found, minimum in needs:
        needed = ".".join(map(str, minimum))
        if found is None:
            add("TODO", f"{label} version not found: CameraK 2.0 needs {needed} or later")
        elif version_tuple(found) < minimum:
            add("STOP", f"{label} is {found}: CameraK 2.0 needs {needed} or later")
        else:
            add("FACT", f"{label} {found}")

    if "iosX64" in ios:
        add("STOP", "iosX64 is a target: CameraK 2.0 has no Intel-simulator artifacts, so remove the target")
    if ios:
        add("FACT", f"iOS targets: {', '.join(sorted(set(ios)))}")
    if desktop:
        add("FACT", f"desktop (JVM) target: {desktop[0] or 'jvm'}")

    if "com.android." in build or "androidTarget" in build:
        # The lowest of every module's: that is the one a manifest merge or a metadata check fails on.
        for setting, minimum in (("minSdk", MIN_ANDROID_SDK), ("compileSdk", MIN_COMPILE_SDK)):
            levels = [int(value) for value in re.findall(rf"\b{setting}(?:Version)?\s*(?:=|\()?\s*(\d+)", build)]
            key_name = setting.replace("Sdk", "") + "-?sdk"
            levels += [
                int(value)
                for key, value in versions.items()
                if re.search(key_name, key, re.IGNORECASE) and value.isdigit()
            ]
            if not levels:
                add("TODO", f"{setting} not found: CameraK needs {minimum} or later")
            elif min(levels) < minimum:
                add("STOP", f"{setting} is {min(levels)}: CameraK needs {minimum} or later")
            else:
                add("FACT", f"Android {setting} {min(levels)}")

    if ios:
        targets = [
            value
            for name, text in texts.items()
            if name.endswith((".pbxproj", ".xcconfig", "project.yml"))
            for value in re.findall(r"(?:IPHONEOS_DEPLOYMENT_TARGET\s*=|deploymentTarget:\s*)\s*\"?(\d+(?:\.\d+)?)", text)
        ]
        low = sorted({value for value in targets if (version_tuple(value) + (0,))[:2] < MIN_IOS})
        if low:
            add("STOP", f"iOS deployment target {', '.join(low)}: CameraK 2.0 needs 16.0 or later")
        elif targets:
            add("FACT", f"iOS deployment target {', '.join(sorted(set(targets)))}")
        else:
            add("TODO", "iOS deployment target not found: set it to 16.0 or later")
        apple = "\n".join(text for name, text in texts.items() if name.endswith((".plist", ".pbxproj", "project.yml", ".xcconfig")))
        if "NSCameraUsageDescription" not in apple:
            add("TODO", "NSCameraUsageDescription not found: iOS kills the app when the camera permission is asked for")

    if desktop:
        if "org.bytedeco" not in build and "javacppPlatform" not in build:
            add("TODO", "no bytedeco natives: the desktop camera fails with NativeLibraryMissing")
        if not re.search(r"coroutines[-.]swing", build):
            add("TODO", "no kotlinx-coroutines-swing: the desktop app crashes when it reads the camera's state")
        if "net.java.dev.jna" not in build:
            add("TODO", "no JNA: on macOS the camera permission can be neither read nor asked for")
    return findings


def main(argv: List[str]) -> int:
    if len(argv) > 1 or argv[:1] in (["-h"], ["--help"]):
        print(__doc__)
        return 0 if argv[:1] in (["-h"], ["--help"]) else 2
    root = Path(argv[0] if argv else ".").resolve()
    if not any((root / name).is_file() for name in ("settings.gradle.kts", "settings.gradle")):
        print(f"{root} has no settings.gradle(.kts); pass the project's root", file=sys.stderr)
        return 2
    wanted = (".gradle", ".kts", "gradle.properties", ".toml", ".kt", ".plist", ".pbxproj", ".xcconfig", "project.yml")
    texts = {
        path.relative_to(root).as_posix(): path.read_text(encoding="utf-8", errors="replace")
        for path in project_files(root)
        if path.name.endswith(wanted)
    }
    findings = inspect(texts)
    for kind, text in findings:
        print(f"{kind}  {text}")
    return 1 if any(kind == "STOP" for kind, _ in findings) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
