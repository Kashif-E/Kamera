<!-- Generated from docs/getting-started/installation.md by scripts/agent_skills.py sync. Edit that page, not this copy. -->

# Installation

## Prerequisites

- Kotlin 2.4 or later with an iOS target: CameraK 2.0 is built with Kotlin 2.4.10, and an older compiler rejects its klibs ("incompatible ABI version"). An Android or desktop project without iOS can use 2.3
- Compose Multiplatform 1.11 or later, the version `camerak` brings
- Gradle 8 or later
- Target platforms:
    - **Android**: API 23+ (Android 6.0), with `compileSdk = 36` or later, which the AndroidX libraries under Compose Multiplatform 1.11 require
    - **iOS**: iOS 16.0+ on arm64 devices and Apple-silicon simulators (there are no Intel-simulator artifacts since 2.0)
    - **Xcode**: 26.3 or later to build the iOS app (CameraK's CI builds with 26.3 and 26.4.1). CameraK 2.0 is built with Kotlin 2.4.10, which is tested with Xcode 26.4, and the Compose Multiplatform 1.11 that `camerak` brings links iOS 26 SDK classes: Xcode 16 fails the app's link with `Undefined symbols: _OBJC_CLASS_$_UIViewLayoutRegion`
    - **Desktop**: JDK 17+

## Step 1: Add Dependencies

Add the dependencies to your shared module's `build.gradle.kts`:

```kotlin
kotlin {
    sourceSets {
        commonMain.dependencies {
            // The camera with its Compose UI; camerak-core alone for an app without Compose
            implementation("dev.kashifmehmood:camerak:2.0.0")

            // Optional plugins
            implementation("dev.kashifmehmood:camerak-media-saver:2.0.0")
            implementation("dev.kashifmehmood:camerak-qr-scanner:2.0.0")
            implementation("dev.kashifmehmood:camerak-ocr:2.0.0")
            implementation("dev.kashifmehmood:camerak-analyzer:2.0.0")
        }
        commonTest.dependencies {
            // The fake camera, for tests only
            implementation("dev.kashifmehmood:camerak-testing:2.0.0")
        }
    }
}
```

| Artifact | What it is |
|----------|-----------|
| `camerak` | The camera and its Compose UI: `rememberCameraKStateHolder`, `CameraKScreen`, `CameraPreview`, `rememberCameraKPermissionState`. It exports `camerak-core`. |
| `camerak-core` | The camera without Compose: `CameraKStateHolder`, its commands and flows, the plugin and frame APIs. |
| `camerak-testing` | `FakeCameraEngine` and `fakeCameraKStateHolder` for your tests. Declare it in a test source set only. |
| `camerak-media-saver`, `camerak-qr-scanner`, `camerak-ocr`, `camerak-analyzer` | The plugins. |
| `camerak-bom` | Pins every CameraK artifact to one version. |

### Using the BOM

Import the BOM once and leave the versions off the CameraK artifacts:

```kotlin
kotlin {
    sourceSets {
        commonMain.dependencies {
            implementation(project.dependencies.platform("dev.kashifmehmood:camerak-bom:2.0.0"))
            implementation("dev.kashifmehmood:camerak")
            implementation("dev.kashifmehmood:camerak-qr-scanner")
        }
    }
}
```

### Using a version catalog

Add to `gradle/libs.versions.toml`:

```toml
[versions]
camerak = "2.0.0"

[libraries]
camerak = { module = "dev.kashifmehmood:camerak", version.ref = "camerak" }
camerak-media-saver = { module = "dev.kashifmehmood:camerak-media-saver", version.ref = "camerak" }
camerak-qr-scanner = { module = "dev.kashifmehmood:camerak-qr-scanner", version.ref = "camerak" }
camerak-ocr = { module = "dev.kashifmehmood:camerak-ocr", version.ref = "camerak" }
camerak-analyzer = { module = "dev.kashifmehmood:camerak-analyzer", version.ref = "camerak" }
camerak-testing = { module = "dev.kashifmehmood:camerak-testing", version.ref = "camerak" }
```

Then use `implementation(libs.camerak)` and the others in the source sets above.

## Step 2: Platform-Specific Setup

### Android

CameraK's own manifest merges `CAMERA` and the camera `uses-feature` entries (all `required="false"`), and the media saver's merges `WRITE_EXTERNAL_STORAGE` capped at API 28. Declare the rest in your `AndroidManifest.xml`:

```xml
<manifest>
    <uses-permission android:name="android.permission.CAMERA" />
    <!-- Recording with audio only -->
    <uses-permission android:name="android.permission.RECORD_AUDIO" />
    <uses-feature android:name="android.hardware.microphone" android:required="false" />
    <!-- MediaSaverPlugin below API 29 only -->
    <uses-permission android:name="android.permission.WRITE_EXTERNAL_STORAGE"
        android:maxSdkVersion="28" />
</manifest>
```

`RECORD_AUDIO` is needed only for a recording with `enableAudio = true` in its `VideoConfiguration`; without it such a recording fails with `CameraKError.Permission` and nothing records. The permission makes Google Play hide the app from devices without a microphone unless the `uses-feature` line says that it is not required. `WRITE_EXTERNAL_STORAGE` grants nothing from API 29, where MediaStore needs no permission for the app's own media, so keep it capped at 28. An app that needs a camera to install declares `android.hardware.camera` with `required="true"` itself.

### iOS

Add the usage descriptions to `Info.plist`. iOS terminates an app that asks for a permission whose usage description is missing, so declare every key for the features you use:

```xml
<!-- Every camera session -->
<key>NSCameraUsageDescription</key>
<string>Camera access is needed to take photos and videos</string>
<!-- Recording with audio (enableAudio = true) -->
<key>NSMicrophoneUsageDescription</key>
<string>Microphone access is needed to record sound with videos</string>
<!-- Saving to Photos with MediaSaverPlugin -->
<key>NSPhotoLibraryAddUsageDescription</key>
<string>Photo library access is needed to save your photos and videos</string>
<!-- Reading a saved photo back with MediaSaverPlugin.readBytes -->
<key>NSPhotoLibraryUsageDescription</key>
<string>Photo library access is needed to show the photos you saved</string>
```

| Key | Needed for |
|-----|-----------|
| `NSCameraUsageDescription` | Every camera session |
| `NSMicrophoneUsageDescription` | A recording with `enableAudio = true`; recordings are silent by default |
| `NSPhotoLibraryAddUsageDescription` | Saving captures or recordings to Photos with `MediaSaverPlugin` |
| `NSPhotoLibraryUsageDescription` | Reading a saved photo back with `MediaSaverPlugin.readBytes` |

Captures and recordings are written to the app's own `Documents/CameraK`, which needs no key. `MediaSaverPlugin.readBytes` fetches the saved asset from Photos by its identifier, which the add-only access that CameraK requests cannot do, so an app that calls it asks for read access itself.

Set the app's deployment target to iOS 16.0 or later. On an older system the camera reports `CameraKState.Error` with `CameraKError.Unsupported(CameraFeature.PLATFORM_VERSION)`.

### Desktop (JVM)

CameraK depends only on bytedeco's Java bindings (`javacv`, `javacpp`, `ffmpeg`, `videoinput`; the OCR plugin adds `tesseract` and `leptonica`), so your app chooses which operating systems' natives it ships. Windows captures through FFmpeg's dshow input, so it needs the `javacpp` and `ffmpeg` natives like the other platforms and no `videoinput` natives: CameraK does not load them. Either declare the classifier jars for each platform you ship:

```kotlin
// desktopMain, one line per library and per platform (macosx-arm64, macosx-x86_64, linux-x86_64,
// linux-arm64, windows-x86_64)
runtimeOnly("org.bytedeco:javacpp:1.5.12:macosx-arm64")
runtimeOnly("org.bytedeco:ffmpeg:7.1.1-1.5.12:macosx-arm64")
runtimeOnly("org.bytedeco:tesseract:5.5.1-1.5.12:macosx-arm64")     // camerak-ocr only
runtimeOnly("org.bytedeco:leptonica:1.85.0-1.5.12:macosx-arm64")    // camerak-ocr only
```

or depend on the `-platform` artifacts (`ffmpeg-platform`, `javacpp-platform`, ...) and narrow them with the [`org.bytedeco.gradle-javacpp-platform`](https://github.com/bytedeco/gradle-javacpp) plugin, setting `javacppPlatform` (or `-Djavacpp.platform=macosx-arm64` on the Gradle command line) to the platforms you ship. Without natives the camera does not open: the holder's state becomes `CameraKState.Error` with `CameraKError.NativeLibraryMissing`, which names the bytedeco platform and keeps JavaCV's `NoClassDefFoundError` ("Could not initialize class org.bytedeco.ffmpeg.global.avutil") as its cause. The OCR plugin's recognitions fail the same way without the Tesseract natives. The Sample's `build.gradle.kts` adds the natives for the machine that builds it.

Also add a main dispatcher, which coroutines do not have on the JVM by themselves:

```kotlin
runtimeOnly("org.jetbrains.kotlinx:kotlinx-coroutines-swing:1.11.0")   // desktopMain
```

Without it the app compiles, then crashes when the camera screen opens with "Module with the Main dispatcher is
missing": `collectAsStateWithLifecycle`, which these docs use to read the holder's state, runs on `Dispatchers.Main`.
Projects from the Kotlin Multiplatform wizard already have it. Its version must match the project's
`kotlinx-coroutines-core`.

On macOS, also ship JNA, which CameraK declares compile-only:

```kotlin
runtimeOnly("net.java.dev.jna:jna:5.14.0")   // desktopMain
```

CameraK reads the camera's authorization and lists the cameras through it. Without JNA the app offers only the default camera, and `CameraKPermission.CAMERA` reads `NotDetermined` until the camera opens, which shows macOS's prompt. A screen that shows the camera only once `rememberCameraKPermissionState` reports `allGranted` therefore never opens it on macOS without JNA: `launchRequest()` has no way to ask.

On macOS, a packaged app (DMG or PKG) that opens the camera without a camera usage description is
denied or killed by the system's privacy controls (TCC), and so is one that records audio without a
microphone usage description. CameraK does not ask macOS for a permission the packaged app gives no
usage description for: it logs the missing key, the permission stays `NotDetermined`, and a
recording with audio fails with `Permission(MICROPHONE, NotDetermined)`. `./gradlew run` does not show the problem, because the terminal
already holds the permissions. Add the descriptions, and the camera and microphone entitlements for
a signed build with the hardened runtime, to `compose.desktop`:

```kotlin
compose.desktop {
    application {
        nativeDistributions {
            macOS {
                infoPlist {
                    extraKeysRawXml = """
                        <key>NSCameraUsageDescription</key>
                        <string>This app needs camera access to capture photos</string>
                        <!-- Recording with audio (enableAudio = true) -->
                        <key>NSMicrophoneUsageDescription</key>
                        <string>Microphone access is needed to record sound with videos</string>
                    """.trimIndent()
                }
                entitlementsFile.set(project.file("macos/entitlements.plist"))
                runtimeEntitlementsFile.set(project.file("macos/runtime-entitlements.plist"))
            }
        }
    }
}
```

Both entitlements files grant `com.apple.security.device.camera`, and
`com.apple.security.device.audio-input` for a recording with audio, plus what the JVM and JavaCV's
native libraries need under the hardened runtime:

```xml
<key>com.apple.security.cs.allow-jit</key>
<true/>
<key>com.apple.security.cs.allow-unsigned-executable-memory</key>
<true/>
<key>com.apple.security.cs.disable-library-validation</key>
<true/>
<key>com.apple.security.device.camera</key>
<true/>
<key>com.apple.security.device.audio-input</key>
<true/>
```

A recording with `enableAudio = true` records the default microphone on macOS, Linux and Windows. On
macOS CameraK asks for the microphone, which shows the system's prompt, the first time one starts or
`prepareRecording` runs, and `launchRequest()` asks for the camera and the microphone it lists. A machine with no microphone fails the recording with
`CameraKError.Unsupported(CameraFeature.AUDIO)`. The Sample's `Sample/build.gradle.kts` and
`Sample/macos/` show the full setup.

#### Windows on ARM

bytedeco's releases (1.5.12 to 1.5.14) have no `windows-arm64` natives; its 1.5.15 snapshots do. A build for Windows on ARM pins javacv, javacpp and FFmpeg to those snapshots itself: CameraK publishes no platform for it, because Maven Central refuses a release that pins snapshots. Add bytedeco's snapshot repository, for its group only:

```kotlin
// settings.gradle.kts
dependencyResolutionManagement {
    repositories {
        mavenCentral()
        maven("https://central.sonatype.com/repository/maven-snapshots/") {
            mavenContent {
                snapshotsOnly()
                includeGroup("org.bytedeco")
            }
        }
    }
}
```

then the snapshots and their natives. Gradle takes these versions over the older ones CameraK
depends on, since they are higher:

```kotlin
// desktopMain, in the build you ship to Windows on ARM
implementation("org.bytedeco:javacv:1.5.15-SNAPSHOT")
implementation("org.bytedeco:javacpp:1.5.15-SNAPSHOT")
implementation("org.bytedeco:ffmpeg:9.0.2-1.5.15-SNAPSHOT")
runtimeOnly("org.bytedeco:javacpp:1.5.15-SNAPSHOT:windows-arm64")
runtimeOnly("org.bytedeco:ffmpeg:9.0.2-1.5.15-SNAPSHOT:windows-arm64")
```

What it costs:

- **They pin every desktop OS in that build.** The versions apply to the whole desktop classpath, so a macOS or Linux build that includes them also runs on the snapshots. Add them only in the build you ship to Windows on ARM, for example behind a Gradle property.
- **Snapshots move.** bytedeco republishes them, and Maven Central deletes snapshots after 90 days, so a build that resolved today may not resolve later. If the app uses Gradle dependency verification, trust the snapshots by version (`<trust group="org.bytedeco" version=".*-SNAPSHOT" regex="true"/>`), since their checksums change with every publish.
- **No OCR.** Tesseract has no `windows-arm64` natives, so `camerak-ocr` fails with `NativeLibraryMissing`.

CI runs CameraK's desktop tests on a Windows on ARM runner on these snapshots. That runner has no camera, so opening a real camera on Windows on ARM has not been tested yet.

Once bytedeco releases 1.5.15, a CameraK release moves to it and these lines go.

## Step 3: Check the setup

```kotlin
@Composable
fun CameraCheck() {
    val holder = rememberCameraKStateHolder()
    val state by holder.cameraState.collectAsStateWithLifecycle()

    when (val current = state) {
        CameraKState.Idle, CameraKState.Starting -> CircularProgressIndicator()
        CameraKState.Ready, is CameraKState.Interrupted -> Text("The camera is open")
        is CameraKState.Error -> Text("Camera error: ${current.error}")
        CameraKState.Closed -> Unit
    }
}
```

`Error` with `CameraKError.Permission` means the camera permission is not granted yet; ask for it with `rememberCameraKPermissionState(CameraKPermission.CAMERA)` (see the [Quick Start](https://github.com/Kashif-E/Kamera/blob/main/docs/getting-started/quick-start.md)).

## Troubleshooting

### Android: the build fails its manifest merge

CameraK needs `minSdk = 23` or higher.

### Android: `checkDebugAarMetadata` fails

Set `compileSdk = 36` or later.

### iOS: the app is killed when the camera opens

`Info.plist` lacks `NSCameraUsageDescription`, or `NSMicrophoneUsageDescription` for a recording with audio.

### Desktop: `NativeLibraryMissing`

Add the bytedeco natives for the platform you run on (above).

## Next Steps

- [Quick Start](https://github.com/Kashif-E/Kamera/blob/main/docs/getting-started/quick-start.md): build your first camera screen
- [Configuration](configuration.md): every `CameraConfiguration` field
- [Migrating from 1.x](https://github.com/Kashif-E/Kamera/blob/main/docs/migration/2.0.md)
