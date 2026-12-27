#!/usr/bin/env python3
"""Find CameraK 1.x in a Gradle project and rewrite the part of it that is mechanical.

Usage:
  migrate_1x.py scan    [PROJECT_ROOT]           list every 1.x use, with the guide section that replaces it
  migrate_1x.py rewrite [PROJECT_ROOT]           show the mechanical rewrite as a diff; writes nothing
  migrate_1x.py rewrite [PROJECT_ROOT] --apply   write it

`rewrite` changes only what has one right answer: Maven coordinates and their versions, package names
in Kotlin and R8 rules, and the image saver's renamed types. Every call that changed shape is left for
a person or an agent, and `scan` lists it.

`scan` matches names, not types. A name it lists can belong to the app, and a file that uses a 1.x
value without importing CameraK can be missed, so the compiler has the last word. The section numbers
are those of references/migration-guide.md.

`scan` exits 0 when nothing is left, 1 when something is; `rewrite` exits 0. Both exit 2 if the root is
not a Gradle project. Python 3.8 or later, standard library only.
"""

from __future__ import annotations

import argparse
import difflib
import os
import re
import sys
from pathlib import Path
from typing import Dict, Iterator, List, NamedTuple, Pattern, Tuple

TARGET_VERSION = "2.0.0"
OLD_GROUP = "io.github.kashif-mehmood-km"
NEW_GROUP = "dev.kashifmehmood"

SKIPPED_DIRECTORIES = {".git", ".gradle", ".idea", ".kotlin", "build", "node_modules", "Pods", "DerivedData"}
BUILD_FILES = (".gradle", ".gradle.kts", ".versions.toml")
RULE_FILES = (".pro", ".cfg")
SCANNED_FILES = BUILD_FILES + RULE_FILES + (".kt", ".swift", ".xml", ".plist")

# 1.x artifact id -> 2.0 artifact id. video_recorder_plugin is absent on purpose: it has no successor.
ARTIFACTS = {
    "camerak": "camerak",
    "image_saver_plugin": "camerak-media-saver",
    "qr_scanner_plugin": "camerak-qr-scanner",
    "ocr_plugin": "camerak-ocr",
    "analyzer_plugin": "camerak-analyzer",
}
# Suffixes of the per-target artifacts. 2.0 has no Intel-simulator one, so -iosx64 is not rewritten.
TARGET_SUFFIX = r"(?:-android|-desktop|-iosarm64|-iossimulatorarm64)?"

PACKAGES = {
    "com.kashif.cameraK": "dev.kashifmehmood.camerak",
    "com.kashif.qrscannerplugin": "dev.kashifmehmood.camerak.qrscanner",
    "com.kashif.ocrPlugin": "dev.kashifmehmood.camerak.ocr",
    "com.kashif.analyzerPlugin": "dev.kashifmehmood.camerak.analyzer",
    "com.kashif.imagesaverplugin": "dev.kashifmehmood.camerak.mediasaver",
}
# Renamed with the image saver's package; applied only in a file that imports it.
SAVER_TYPES = {
    "rememberImageSaverPlugin": "rememberMediaSaverPlugin",
    "ImageSaverPlugin": "MediaSaverPlugin",
    "ImageSaverConfig": "MediaSaverConfig",
}


class Rule(NamedTuple):
    pattern: Pattern[str]
    section: str
    replacement: str


def names(*words: str) -> str:
    return r"\b(?:" + "|".join(words) + r")\b"


# What a 1.x app can still contain, in the guide's order. First match on a line wins.
RULES: List[Rule] = [
    Rule(re.compile(pattern), section, replacement)
    for pattern, section, replacement in (
        (r"video_recorder_plugin|com\.kashif\.videorecorderplugin", "8", "delete it: the holder records"),
        (re.escape(OLD_GROUP) + r":[\w-]+-iosx64", "1", "delete it: 2.0 has no Intel-simulator artifacts"),
        (re.escape(OLD_GROUP), "1", f"{NEW_GROUP} and the 2.0 artifact id (run `rewrite`)"),
        (r"com\.kashif\.(?:cameraK|qrscannerplugin|ocrPlugin|analyzerPlugin|imagesaverplugin)\b", "2", "the dev.kashifmehmood.camerak packages (run `rewrite`)"),
        (r"\brememberCameraKState\b", "3", "rememberCameraKStateHolder(config, plugins = listOf(...))"),
        (r"\bCameraKScreen\(\s*cameraState\b", "3", "CameraKScreen(holder)"),
        (names("CameraPreviewView"), "3", "CameraPreview(holder)"),
        (names("DefaultLoadingScreen", "DefaultErrorScreen", "LocalCameraKStateHolder"), "3", "your own slots; pass the holder"),
        (r"\bshowPreview\b", "12", "the holder without CameraPreview"),
        (r"\bCameraKState\.Initializing\b", "4", "CameraKState.Idle and CameraKState.Starting"),
        (names("takePictureToFile", "takePicture", "captureImage"), "5", "holder.capture()"),
        (names("ImageCaptureResult", "VideoCaptureResult"), "5", "CameraKResult<CapturedImage>, CameraKResult<RecordedVideo>"),
        (names("toggleFlashMode", "toggleTorchMode", "toggleCameraLens"), "5", "cycleFlashMode(), toggleTorch(), toggleLens() from camerak.controls"),
        (names("setPreferredCameraDeviceType", "getPreferredCameraDeviceType"), "5", "holder.selectCamera(lens, deviceType)"),
        (names("getCameraCapabilities"), "5", "holder.capabilities"),
        (names("getController", "getReadyCameraController", "updateUIState", "emitEvent", "pluginScope"), "15", "the holder's commands and flows"),
        (names("CameraController"), "15", "CameraKStateHolder"),
        (names("addImageCaptureListener", "removeImageCaptureListener"), "5", "collect holder.captures"),
        (names("setOnOrientationChangedListener"), "15", "collect holder.deviceOrientation"),
        (names("startSession", "stopSession"), "12", "holder.start(), holder.stop(); Compose does both"),
        (r"\.(?:lastError|zoomLevel|recordingDurationMs)\b", "6", "cameraState's Error, holder.zoom, rememberRecordingElapsed(holder)"),
        (r"\buiState\.(?:maxZoom|isRecording|isPaused|imageFormat|qualityPrioritization)\b", "6", "holder.zoom, holder.recordingState, the configuration"),
        (names("getZoom", "getMaxZoom"), "6", "holder.zoom.value"),
        (names("InvalidConfigurationException"), "7", "CameraKError.Unsupported"),
        (names("VideoRecorderPlugin", "rememberVideoRecorderPlugin", "recordingEvents"), "8", "holder.startRecording(...), stopRecording()"),
        (names("maxDurationMs"), "8", "maxDuration: Duration?"),
        (r"\bDirectory\.(?:PICTURES|DCIM|DOCUMENTS)\b|\benums\.Directory\b", "9", "GalleryDestination in MediaSaverConfig, plus MediaSaverPlugin"),
        (names("isAutoSave", "customFolderName", "saveImage", "getByteArrayFrom"), "9", "autoSave, folderName, save(image), readBytes(saved)"),
        (names("ImageSaverPlugin", "rememberImageSaverPlugin", "ImageSaverConfig"), "9", "MediaSaverPlugin, rememberMediaSaverPlugin, MediaSaverConfig { }"),
        (names("createPlatformImageSaverPlugin"), "9", "rememberMediaSaverPlugin"),
        (names("getQrCodeFlow", "ScannerHandle", "startScanning", "pauseScanning", "resumeScanning"), "10", "results, pause(), resume()"),
        (names("ocrFlow", "textFlow", "extractTextFromBitmap", "RecognitionHandle", "startRecognition", "stopRecognition"), "10", "results, recognize(image), pause(), resume()"),
        (names("getAnalyzerFlow", "AnalyzerHandle", "startAnalyzer", "stopAnalyzer"), "10", "results, pause(), resume()"),
        (names("attachToStateHolder"), "10", "pass the plugin to the holder"),
        (r"\bonAttach\(\s*\w+\s*:\s*CameraKStateHolder\b", "10", "onAttach(context: CameraKPluginContext)"),
        (r"\bCameraKEvent\.(?:None|ImageCaptured|CaptureFailed|QRCodeScanned|TextRecognized|PermissionDenied|Recording(?:Started|Stopped|Failed|MaxDurationReached))\b", "15", "command results, holder.captures, plugin results, RecordingEnded"),
        (names("providePermissions", "RequestCameraPermission", "RequestStoragePermission", "RequestMicrophonePermission"), "11", "rememberCameraKPermissionState(...)"),
        (r"\bCameraConfiguration\(\s*(?:\w+\s*=|$)|\bVideoConfiguration\(\s*(?:\w+\s*=|$)", "13", "the CameraConfiguration { } and VideoConfiguration { } DSL"),
        (names("CameraControllerBuilder", "createAndroidCameraControllerBuilder", "createIOSCameraControllerBuilder", "DesktopCameraControllerBuilder", "customGrabber", "setGrabber"), "13", "the DSL; CameraKPlatformContext(grabberFactory) on desktop"),
        (r"\bRATIO_9_16\b", "13", "AspectRatio.RATIO_16_9"),
        (r"\bRotation\.ROTATION_", "15", "DeviceOrientation"),
        (names("CameraGrabber", "grabCurrentFrame", "ImagePanel", "FrameConverter", "BurstCaptureManager"), "15", "CameraPreview(holder), holder.capture(), holder.frames"),
    )
]


def project_files(root: Path) -> Iterator[Path]:
    for directory, directories, files in os.walk(root):
        directories[:] = sorted(name for name in directories if name not in SKIPPED_DIRECTORIES)
        for name in sorted(files):
            if name.endswith(SCANNED_FILES):
                yield Path(directory) / name


def scan_text(text: str, build_file: bool = False) -> List[Tuple[int, Rule, str]]:
    """Each line of [text] that names 1.x API. In a build file only coordinates and packages count."""
    rules = [rule for rule in RULES if rule.section in ("1", "2", "8")] if build_file else RULES
    found = []
    for number, line in enumerate(text.splitlines(), 1):
        if line.lstrip().startswith(("//", "*", "/*", "#")):
            continue
        rule = next((rule for rule in rules if rule.pattern.search(line)), None)
        if rule:
            found.append((number, rule, line.strip()))
    return found


def uses_camerak(text: str) -> bool:
    return any(package in text for package in (*PACKAGES, *PACKAGES.values(), "com.kashif.videorecorderplugin", OLD_GROUP))


def rewrite_coordinates(text: str) -> str:
    ids = "|".join(ARTIFACTS)
    group = re.escape(OLD_GROUP)

    def moved(match: "re.Match[str]") -> str:
        version = f":{TARGET_VERSION}" if match["version"] and "$" not in match["version"] else match["version"] or ""
        return f"{NEW_GROUP}:{ARTIFACTS[match['id']]}{match['suffix']}{version}"

    # "group:artifact" and "group:artifact:version", in a string or a catalog's `module`.
    text = re.sub(rf"{group}:(?P<id>{ids})(?P<suffix>{TARGET_SUFFIX})(?P<version>:[^\"'@:]+)?(?=[\"'@:])", moved, text)
    # group = "...", name = "..."
    return re.sub(
        rf'(?P<head>group\s*[=:]\s*["\']){group}(?P<middle>["\']\s*,\s*(?:name|module)\s*[=:]\s*["\'])(?P<id>{ids})(?P<suffix>{TARGET_SUFFIX})(?=["\'])',
        lambda m: f"{m['head']}{NEW_GROUP}{m['middle']}{ARTIFACTS[m['id']]}{m['suffix']}",
        text,
    )


def rewrite_catalog_versions(before: str, after: str) -> str:
    """Move the version keys and inline versions of the catalog entries rewrite_coordinates changed. A key
    another library also uses keeps its value: moving it would move that library too."""
    lines = after.splitlines(keepends=True)
    changed = {i for i, (old, new) in enumerate(zip(before.splitlines(), after.splitlines())) if old != new}
    reference = re.compile(r'version\.ref\s*=\s*"([^"]+)"')
    ours = {m.group(1) for i in changed for m in [reference.search(lines[i])] if m}
    # The retired recorder's entry shares the key and is deleted by hand, so it does not hold the key back.
    shared = {
        m.group(1)
        for i, line in enumerate(lines)
        for m in [reference.search(line)]
        if m and i not in changed and "video_recorder_plugin" not in line
    }
    for i in changed:
        lines[i] = re.sub(r'(\bversion\s*=\s*")[^"]+(")', rf"\g<1>{TARGET_VERSION}\g<2>", lines[i])
    for i, line in enumerate(lines):
        key = re.match(r'\s*([\w.-]+)\s*=\s*"[^"]*"', line)
        if key and key.group(1) in ours - shared:
            lines[i] = re.sub(r'(=\s*")[^"]*(")', rf"\g<1>{TARGET_VERSION}\g<2>", line, count=1)
    return "".join(lines)


def rewrite_text(name: str, text: str) -> str:
    if name.endswith(BUILD_FILES):
        moved = rewrite_coordinates(text)
        return rewrite_catalog_versions(text, moved) if name.endswith(".toml") else moved
    if not name.endswith((".kt",) + RULE_FILES):
        return text
    renames_saver = "com.kashif.imagesaverplugin" in text
    for old, new in PACKAGES.items():
        text = re.sub(rf"\b{re.escape(old)}(?=\.)", new, text)
    if renames_saver:
        for old, new in SAVER_TYPES.items():
            text = re.sub(rf"\b{old}\b", new, text)
    return text


def unmoved_versions(name: str, text: str) -> List[str]:
    """The rewritten coordinates whose version is a variable, or a catalog key another library shares."""
    if not name.endswith(BUILD_FILES):
        return []
    keys = dict(re.findall(r'(?m)^\s*([\w.-]+)\s*=\s*"([^"]*)"', text))
    notes = []
    for number, line in enumerate(text.splitlines(), 1):
        if NEW_GROUP not in line:
            continue
        reference = re.search(r'version\.ref\s*=\s*"([^"]+)"', line)
        if reference and not keys.get(reference.group(1), TARGET_VERSION).startswith("2."):
            notes.append(f"{name}:{number}: version.ref {reference.group(1)} is not {TARGET_VERSION}; give CameraK its own key")
        elif re.search(rf"{re.escape(NEW_GROUP)}:[\w-]+:\$", line):
            notes.append(f"{name}:{number}: the version is a variable; set it to {TARGET_VERSION}")
    return notes


def read_project(root: Path) -> Dict[str, str]:
    texts = {}
    for path in project_files(root):
        # newline="" keeps CRLF files CRLF through a rewrite.
        with open(path, encoding="utf-8", errors="surrogateescape", newline="") as file:
            texts[path.relative_to(root).as_posix()] = file.read()
    return texts


def run_scan(root: Path) -> int:
    total = 0
    for name, text in read_project(root).items():
        build_file = name.endswith(BUILD_FILES)
        if not uses_camerak(text):
            continue
        for number, rule, line in scan_text(text, build_file):
            total += 1
            print(f"{name}:{number}: {line[:120]}\n    guide section {rule.section}: {rule.replacement}")
    for model in root.rglob("com/kashif/ocrPlugin/tessdata/eng.traineddata"):
        if not SKIPPED_DIRECTORIES.intersection(model.relative_to(root).parts):
            total += 1
            print(f"{model.relative_to(root).as_posix()}\n    guide section 2: move it to dev/kashifmehmood/camerak/ocr/tessdata/")
    print(f"\n{total} line(s) of CameraK 1.x left" if total else "No CameraK 1.x found")
    return 1 if total else 0


def run_rewrite(root: Path, apply: bool) -> int:
    changed = 0
    notes: List[str] = []
    for name, text in read_project(root).items():
        moved = rewrite_text(name, text)
        notes += unmoved_versions(name, moved)
        if moved == text:
            continue
        changed += 1
        if apply:
            with open(root / name, "w", encoding="utf-8", errors="surrogateescape", newline="") as file:
                file.write(moved)
            print(f"rewrote {name}")
        else:
            diff = difflib.unified_diff(text.splitlines(), moved.splitlines(), f"a/{name}", f"b/{name}", lineterm="", n=0)
            print("\n".join(diff))
    print(f"\n{changed} file(s) {'rewritten' if apply else 'would change; run again with --apply'}")
    for note in notes:
        print(f"BY HAND  {note}")
    return 0


def main(argv: List[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=("scan", "rewrite"))
    parser.add_argument("root", nargs="?", default=".")
    parser.add_argument("--apply", action="store_true", help="with rewrite: write the files")
    arguments = parser.parse_args(argv)
    root = Path(arguments.root).resolve()
    if not any((root / name).is_file() for name in ("settings.gradle.kts", "settings.gradle")):
        print(f"{root} has no settings.gradle(.kts); pass the project's root", file=sys.stderr)
        return 2
    return run_scan(root) if arguments.command == "scan" else run_rewrite(root, arguments.apply)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
