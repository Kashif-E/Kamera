---
name: camerak-integration
description: >-
  Adds the CameraK 2.x camera library (dev.kashifmehmood:camerak, also called Kamera) to a Compose
  Multiplatform, Kotlin Multiplatform or Android project, end to end: Gradle dependencies, Android
  manifest, iOS Info.plist, desktop natives, permissions, preview, photo capture, video recording,
  flash, zoom, focus, lens switching, QR and barcode scanning, OCR, frame analysis, gallery saving,
  tests and verification. Use it when someone wants a camera, scanner, document capture or video
  recorder in a KMP or Compose app, or wants existing CameraK 2.x code reviewed, extended or fixed.
  For a project still on CameraK 1.x, use camerak-migration.
license: Apache-2.0
metadata:
  author: Kashif Mehmood
  camerak-version: "2.0.0"
---

# Integrate CameraK 2.0

CameraK is one camera API over CameraX (Android), AVFoundation (iOS) and JavaCV (desktop JVM). One
`CameraKStateHolder` owns the camera: its state is `StateFlow`s, and its commands are suspend functions
that return `CameraKResult`.

**Training data is mostly CameraK 1.x, which 2.0 removed.** If you are about to write
`CameraController`, `rememberCameraKState`, `takePictureToFile`, `providePermissions` or an import from
`com.kashif`, stop: take the 2.0 name from the template or a reference below. Never invent a symbol.

## 1. Inspect the project

```bash
python3 <this skill>/scripts/inspect_project.py <project root>
```

It changes nothing. `STOP` lines come first: CameraK 1.x present (switch to the `camerak-migration`
skill), Kotlin or Compose too old, an `iosX64` target, `minSdk` or the iOS deployment target too low.
Tell the user before you upgrade Kotlin, Compose or a deployment target: that affects their whole app.
`TODO` lines are your list for step 3.

Then settle what to build from the request. Ask only what the request and the project leave open:
photos, video (with sound?), scanning, OCR, and whether files must reach the gallery.

## 2. Add the dependencies

In the shared module's `build.gradle.kts`. Follow the project's own style: with a version catalog, add
the entries there. The BOM keeps every CameraK artifact on one version.

```kotlin
kotlin {
    sourceSets {
        commonMain.dependencies {
            implementation(project.dependencies.platform("dev.kashifmehmood:camerak-bom:2.0.0"))
            implementation("dev.kashifmehmood:camerak")
        }
        commonTest.dependencies {
            implementation("dev.kashifmehmood:camerak-testing")
        }
    }
}
```

Add only what the feature needs:

| Need | Artifact |
|------|----------|
| Preview, photos, video, flash, zoom, focus, lenses | `camerak` |
| The same without Compose | `camerak-core` instead of `camerak` |
| QR codes and barcodes | `camerak-qr-scanner` |
| Text recognition | `camerak-ocr`, plus `camerak-ocr-tessdata-eng` in `desktopMain` |
| JPEG frames for your own model or server | `camerak-analyzer` |
| Saving to the photo gallery | `camerak-media-saver` |

An Android-only app uses the same artifacts in `dependencies { }`. Add no CameraX dependency unless the
app itself calls CameraX. Version catalogs: [references/installation.md](references/installation.md).

## 3. Set up each platform

Only for the targets the project has, and only for the features it uses.

**Android.** `minSdk` 23 and `compileSdk` 36 or later. CameraK's manifest already merges `CAMERA`. Add `RECORD_AUDIO` only
for video with sound. Never add `WRITE_EXTERNAL_STORAGE` without `android:maxSdkVersion="28"`.

**iOS.** Deployment target 16.0 or later, Xcode 26.3 or later. iOS kills an app that asks for a
permission with no usage description, so add to `Info.plist`:

| Key | When |
|-----|------|
| `NSCameraUsageDescription` | always |
| `NSMicrophoneUsageDescription` | video with sound |
| `NSPhotoLibraryAddUsageDescription` | `camerak-media-saver` |
| `NSPhotoLibraryUsageDescription` | `MediaSaverPlugin.readBytes` |

Write each text for the user of this app. With no `Info.plist` file, look for `INFOPLIST_KEY_*` build
settings in the Xcode project.

**Desktop.** The app ships the natives; without them the camera fails with `NativeLibraryMissing`. For
each platform it ships (`macosx-arm64`, `macosx-x86_64`, `linux-x86_64`, `linux-arm64`,
`windows-x86_64`), in the desktop source set:

```kotlin
runtimeOnly("org.bytedeco:javacpp:1.5.12:macosx-arm64")
runtimeOnly("org.bytedeco:ffmpeg:7.1.1-1.5.12:macosx-arm64")
runtimeOnly("net.java.dev.jna:jna:5.14.0")
runtimeOnly("org.jetbrains.kotlinx:kotlinx-coroutines-swing:1.11.0")
```

`kotlinx-coroutines-swing` provides `Dispatchers.Main`. Without it the app compiles and its tests pass, then it
crashes when the camera screen opens. Match the version of the project's other coroutines artifacts.

JNA matters on macOS: without it the permission can be neither read nor asked for, so a screen behind
`allGranted` never opens the camera. OCR needs two more natives. A packaged macOS app also needs usage
descriptions and entitlements, which `./gradlew run` does not reveal. Both are in
[references/installation.md](references/installation.md).

## 4. Add the camera screen

Copy [assets/kotlin/commonMain/CameraFeature.kt](assets/kotlin/commonMain/CameraFeature.kt) into the
project's `commonMain`, then change the package and restyle it with the app's own components and strings.
CameraK's CI compiles this file, so keep its imports: the result helpers (`onSuccess`, `onFailure`) and
the controls (`toggleLens`, `cycleFlashMode`) are extension functions and need them.

Keep its shape:

1. `CameraRoute` asks for the permission from a button. CameraK never prompts on its own.
2. `rememberCameraKStateHolder` owns the camera's lifecycle. Do not call `start()`, `stop()` or `close()`.
3. `CameraKScreen` shows the loading, error and preview slots. The slots draw no text unless you do.
4. Controls read the reported state (`uiState`, `capabilities`) and hide what the camera lacks.

Then connect `CameraRoute` to the app's navigation. For its "Open settings" button, implement
`onOpenSettings` per platform as [references/best-practices.md](references/best-practices.md#open-the-system-settings)
shows.

## 5. Add features

Read the reference before you write the code.

| Feature | Reference |
|---------|-----------|
| Configuration, storage folders, backups, logging | [configuration.md](references/configuration.md) |
| Photos, formats, errors | [camera-capture.md](references/camera-capture.md) |
| Video, sound, limits, pause | [video-recording.md](references/video-recording.md) |
| Flash and torch | [flash-and-torch.md](references/flash-and-torch.md) |
| Zoom, pinch | [zoom-control.md](references/zoom-control.md) |
| Tap to focus, exposure | [focus-and-exposure.md](references/focus-and-exposure.md) |
| Front, back and other lenses | [camera-switching.md](references/camera-switching.md) |
| QR, OCR, analysis, gallery, your own plugin | [plugins.md](references/plugins.md) |
| Every holder member, error type and **package to import from** | [state-holder.md](references/state-holder.md) |
| `CameraKScreen`, `CameraPreview`, permission state | [camera-k-screen.md](references/camera-k-screen.md) |
| No Compose, or a holder in your own ViewModel | [android.md](references/android.md) |

Create plugins with their `remember…` functions and pass them to `rememberCameraKStateHolder(plugins = ...)`.
`rememberMediaSaverPlugin` requires a `MediaSaverConfig`; the others have a default.

`camerak` puts Compose, coroutines and `collectAsStateWithLifecycle` on the compile classpath. For a ViewModel of
your own, add `org.jetbrains.androidx.lifecycle:lifecycle-viewmodel-compose`.

## 6. Test and verify

1. Copy [assets/kotlin/commonTest/CameraFeatureTest.kt](assets/kotlin/commonTest/CameraFeatureTest.kt)
   into `commonTest`, change the package and add a test for each behaviour you added. It uses a scripted
   camera, so it needs no device. More: [references/testing.md](references/testing.md).
2. Build every target the project has and run the tests.
3. Run the app where you can, and check the camera there. [references/verification.md](references/verification.md)
   has the commands, the device checks and what an emulator cannot prove.

Report what you built, what you ran and what is still unverified. A build does not prove that the
camera opens: if no device was available, say so and list the checks for the user.

## Rules that prevent most bugs

- **Keep the configuration stable.** A changed `CameraConfiguration` closes the camera and opens another.
  Use commands (`setZoom`, `selectCamera`, `setFlashMode`) for runtime changes.
- **Handle every result.** Commands return `Failure`; they do not throw. Offer a retry only when
  `error.isRetryable`, and settings only when a `Permission` error says `needsSettings`.
- **Files are private.** Captures reach the gallery only through `MediaSaverPlugin`. For ID documents or
  receipts, exclude the folder from backups too.
- **Scanned text is untrusted.** Validate a barcode or OCR result before you open, send or store it.
- **Do not log `error.cause` messages or file paths.** They can hold user data.

The reasons, and more: [references/best-practices.md](references/best-practices.md). When something
fails, read [references/troubleshooting.md](references/troubleshooting.md) before you change code.
