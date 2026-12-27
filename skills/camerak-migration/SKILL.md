---
name: camerak-migration
description: >-
  Migrates a Compose Multiplatform, Kotlin Multiplatform or Android project from CameraK (Kamera) 1.x
  or 0.x to 2.0. Rewrites the Maven coordinates (io.github.kashif-mehmood-km to dev.kashifmehmood) and
  the com.kashif packages, then replaces CameraController, rememberCameraKState, ImageCaptureResult,
  VideoRecorderPlugin, ImageSaverPlugin, providePermissions and the old plugin flows, and checks the
  behaviour that changed without a compile error. Use it when someone upgrades CameraK, when a build
  fails on unresolved com.kashif or CameraController references, or when Dependabot or Renovate cannot
  move CameraK past 1.2. For a project with no CameraK yet, use camerak-integration.
license: Apache-2.0
metadata:
  author: Kashif Mehmood
  camerak-version: "2.0.0"
---

# Migrate CameraK 1.x to 2.0

2.0 replaced the camera API. `CameraController` is gone: one `CameraKStateHolder` owns the camera, reports
it as `StateFlow`s, and runs suspend commands that return `CameraKResult`. The Maven group, the artifact ids
and the packages changed too, and the old coordinates do not relocate.

[references/migration-guide.md](references/migration-guide.md) is the complete old-to-new map. "Section N"
below means its section N. **Look every 1.x symbol up there; never guess a 2.0 name.**

Two kinds of change need care. The compiler finds the first. It does not find the second: a migrated app
can build and still lose sound from its videos or photos from the gallery. Step 5 is not optional.

## 1. Take stock

1. Start from a clean git tree and a build that passes. If the 1.x build is already broken, tell the user.
2. List what is there:

   ```bash
   python3 <this skill>/scripts/migrate_1x.py scan <project root>
   ```

3. Read every file it lists, and write down what the app does today: where photos are saved, whether videos
   have sound, when it asks for permissions, what each plugin feeds. Step 5 compares against this list.

## 2. Raise the platform floor

2.0 needs Kotlin 2.4 or later (2.3 for a project with no iOS target), Compose Multiplatform 1.11, iOS 16.0,
Xcode 26.3, `minSdk` 23, `compileSdk` 36 and Java 17, and has no `iosX64` artifacts. These affect the whole app, so agree them with the user first. Do them on 1.x where
it still builds, in a commit of their own, so that a failure has one possible cause.

## 3. Rewrite what is mechanical

```bash
python3 <this skill>/scripts/migrate_1x.py rewrite <project root>          # prints a diff
python3 <this skill>/scripts/migrate_1x.py rewrite <project root> --apply
```

This moves coordinates, versions, packages and the image saver's names. Then, by hand:

- Do each `BY HAND` line it prints.
- Delete `video_recorder_plugin` and its imports. Recording is in the core.
- Add `camerak-media-saver` if the app used `Directory.PICTURES` or `Directory.DCIM`, or never set a
  `directory`: 1.x wrote those photos and videos to the gallery by itself.
- Desktop: add the bytedeco natives, JNA and `kotlinx-coroutines-swing`, from
  [references/installation.md](references/installation.md#desktop-jvm). 1.x brought the natives; 2.0 does not, and
  the build does not tell you: the camera fails, or the app crashes, when the screen opens.
- iOS: add the `Info.plist` keys for the features in use (section 11). Without one, iOS kills the app.
- Declare CameraX or Kermit if the app uses them directly. 1.x leaked them; 2.0 does not.

The project does not compile yet: the 1.x calls are still there. If the user wants commits, this is a good one.

## 4. Replace the API

Go screen by screen in this order. Each step removes the errors that hide the next.

1. **Permissions** (section 11). `providePermissions()` and the `Request…Permission` composables become
   `rememberCameraKPermissionState`, asked from a button.
2. **Entry point** (section 3). `rememberCameraKState(config) { attachPlugin(...) }` becomes
   `rememberCameraKStateHolder(config, plugins = listOf(...))`. Pass the holder wherever the controller went.
3. **Configuration** (section 13). Named arguments become the `{ }` DSL.
4. **States** (section 4). `Initializing` becomes `Idle` and `Starting`. Handle `Interrupted` and `Closed` too.
5. **Commands** (section 5). Each is now a suspend call with a result. Handle its failure.
6. **State reads** (section 6), then **recording** (section 8), **gallery** (section 9) and **plugins**
   (section 10).

The core change:

```kotlin
// 1.x
val cameraState by rememberCameraKState(config = CameraConfiguration(cameraLens = CameraLens.BACK))
when (val state = cameraState) {
    is CameraKState.Ready -> {
        CameraPreviewView(controller = state.controller, modifier = Modifier.fillMaxSize())
        Button(onClick = { scope.launch { state.controller.takePictureToFile() } }) { Text("Capture") }
    }
    is CameraKState.Error -> Text(state.message)
    is CameraKState.Initializing -> CircularProgressIndicator()
}

// 2.0
val holder = rememberCameraKStateHolder(remember { CameraConfiguration { cameraLens = CameraLens.BACK } })
CameraKScreen(
    holder = holder,
    modifier = Modifier.fillMaxSize(),
    loading = { CircularProgressIndicator() },
    error = { error, retry -> if (error.isRetryable) Button(onClick = retry) { Text("Try again") } },
) {
    Button(
        onClick = { scope.launch { holder.capture().onSuccess { photo -> show(photo.path) }.onFailure(::showError) } },
        modifier = Modifier.align(Alignment.BottomCenter),
    ) { Text("Capture") }
}
```

Imports that are easy to miss, all under `dev.kashifmehmood.camerak`:

| Import | For |
|--------|-----|
| `result.onSuccess`, `result.onFailure`, `result.CameraKResult` | command results |
| `controls.cycleFlashMode`, `controls.toggleTorch`, `controls.toggleLens` | the toggles, which are extensions |
| `capture.CapturedImage`, `capture.RecordedVideo` | what a capture and a recording return |
| `recording.RecordingState`, `recording.RecordingEndReason` | recording |
| `error.CameraKError` | errors |
| `permissions.CameraKPermission`, `permissions.PermissionStatus`, `permissions.rememberCameraKPermissionState` | permissions |

`collectAsStateWithLifecycle` is `androidx.lifecycle.compose.collectAsStateWithLifecycle`; `camerak` brings it.

The 2.0 API in full: [the holder](references/state-holder.md), [the Compose UI and permissions](references/camera-k-screen.md),
[recording](references/video-recording.md), [plugins](references/plugins.md),
[configuration](references/configuration.md) and [testing](references/testing.md).

Do not keep the 1.x shape alive with a wrapper named `CameraController`, or with `!!` or a cast on a result.
Do not suppress the deprecation errors: a 1.x hint throws when it runs. If a symbol is not in the guide, search
section 15, then ask the user.

## 5. Check what the compiler cannot see

Go through [references/behaviour-changes.md](references/behaviour-changes.md) line by line against your list
from step 1. For each line that applies, keep the old behaviour or ask the user. Do not let it change silently.

## 6. Verify

1. `migrate_1x.py scan` reports nothing, or only names that belong to the app.
2. Every target builds, with no use of a deprecated CameraK symbol left.
3. Tests pass. Replace 1.x mocks of the controller with `camerak-testing` (section 14).
4. On a device: permission refused and granted, a photo, a photo in the gallery, a video with sound, each
   plugin, rotation, background and return.

Report what changed, each behaviour you kept or changed on purpose, and what you could not run.
