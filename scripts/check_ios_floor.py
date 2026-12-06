#!/usr/bin/env python3
"""Fails when an iOS binary strongly links an Apple symbol that does not exist on its deployment floor.

dyld binds strong symbols when an image loads, so a strong reference to a class or constant Apple added
after the floor kills the app at launch on older systems, before any code runs (#207: the iOS 17
AVCaptureDeviceRotationCoordinator on iOS 16). Weak references resolve to nil and are fine.

Usage: check_ios_floor.py BINARY [--floor 16.0]

BINARY is a linked framework binary or app executable (arm64 device slice). Every strong undefined
symbol from an Apple framework is written into an Objective-C probe and compiled against the iOS SDK
with the floor as the deployment target; Clang's availability diagnostics name the ones newer than it.
Check a release link: a debug link also carries Kotlin/Native's prebuilt platform caches, whose every
getter is linked whether the app uses it or not.
"""
import argparse
import re
import subprocess
import sys
import tempfile
from pathlib import Path

# Symbol prefixes of the Apple frameworks a CameraK app links; everything else (Kotlin, Skia, C++) is skipped.
APPLE = re.compile(
    r"^(AV|CM|CV|CI|CG|CA|CF|NS|UI|PH|VN|MTL|kCV|kCM|kCG|kCF|kCI|kUT|UT|dispatch_|os_|objc_)\w+$")
HEADERS = ["AVFoundation", "UIKit", "CoreImage", "CoreMedia", "CoreVideo", "Photos", "Vision", "ImageIO",
           "Metal", "QuartzCore", "UniformTypeIdentifiers", "Accelerate"]


def strong_undefined(binary: Path) -> tuple[list[str], list[str]]:
    out = subprocess.run(["nm", "-m", str(binary)], capture_output=True, text=True, check=True).stdout
    classes, symbols = set(), set()
    for line in out.splitlines():
        if "(undefined) external" not in line or "weak external" in line:
            continue
        name = line.split()[-1]
        if name.startswith("_OBJC_CLASS_$_"):
            classes.add(name[len("_OBJC_CLASS_$_"):])
        elif name.startswith("_") and not name.startswith("_OBJC_") and APPLE.match(name[1:]):
            symbols.add(name[1:])
    return sorted(classes), sorted(symbols)


def too_new(classes: list[str], symbols: list[str], floor: str) -> list[str]:
    probe = "".join(f"#import <{h}/{h}.h>\n" for h in HEADERS)
    probe += "void camerak_floor_probe(void) {\n"
    probe += "".join(f"  (void)[{c} class];\n" for c in classes)
    probe += "".join(f"  (void)&{s};\n" for s in symbols)
    probe += "}\n"
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / "probe.m"
        src.write_text(probe)
        result = subprocess.run(
            # -fno-spell-checking: a class no SDK header declares (Compose's CMPTextLoupeSession) is
            # otherwise "corrected" to a real one (UITextLoupeSession) and reported in its place.
            ["xcrun", "--sdk", "iphoneos", "clang", "-fsyntax-only", "-fobjc-arc", "-ferror-limit=0",
             "-fno-spell-checking", "-target", f"arm64-apple-ios{floor}",
             "-Wunguarded-availability-new", "-Wunguarded-availability", str(src)],
            capture_output=True, text=True)
    hits = re.findall(r"'(\w+)' is only available on iOS ([\d.]+) or newer", result.stderr)
    return sorted({f"{name} (iOS {version})" for name, version in hits})


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("binary", type=Path)
    parser.add_argument("--floor", default="16.0")
    args = parser.parse_args()
    classes, symbols = strong_undefined(args.binary)
    newer = too_new(classes, symbols, args.floor)
    print(f"{args.binary.name}: {len(classes)} strong Objective-C classes and {len(symbols)} strong Apple "
          f"symbols checked against iOS {args.floor}")
    if newer:
        print(f"strongly linked but newer than iOS {args.floor} (the app dies at launch below them):")
        for entry in newer:
            print(f"  {entry}")
        return 1
    print("none newer than the floor")
    return 0


if __name__ == "__main__":
    sys.exit(main())
