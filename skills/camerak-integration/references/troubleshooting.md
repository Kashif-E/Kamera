<!-- Generated from docs/troubleshooting.md by scripts/agent_skills.py sync. Edit that page, not this copy. -->

# Troubleshooting

Most problems show up as `CameraKState.Error(error)` or a command's `Failure(error)`. The error's
type says what went wrong, `isRetryable` whether trying again can help, and `cause` keeps the
platform's throwable. Turn on logging to see more:

```kotlin
CameraKLogger.enabled = true
```

## Installation

### "Could not find dev.kashifmehmood:camerak"

Check that `mavenCentral()` is in your repositories and that the version is `2.0.0`. CameraK 2.0 is
published under the group `dev.kashifmehmood`. The 1.x coordinates (`camerak` and the plugin ids such
as `qr_scanner_plugin`, in the 1.x group) resolve only to 1.x and do not relocate; switch to the new
group and ids (see the [migration guide](https://github.com/Kashif-E/Kamera/blob/main/docs/migration/2.0.md)).

### "Incompatible ABI version" or "incompatible version of Kotlin"

The project's Kotlin is too old to read CameraK: 2.4 or later is needed with an iOS target, 2.3 without
one. See [Installation](installation.md#prerequisites).

### Desktop: "Module with the Main dispatcher is missing"

Add `kotlinx-coroutines-swing` to `desktopMain`, as [Installation](installation.md#desktop-jvm) shows.

### Unresolved references after upgrading

2.0 replaced the 1.x API. The IDE offers a quick fix for most 1.x calls; the
[migration guide](https://github.com/Kashif-E/Kamera/blob/main/docs/migration/2.0.md) maps the rest.

## Permissions

### `Error(Permission(CAMERA, status))`

The holder never prompts. Ask with `rememberCameraKPermissionState(CameraKPermission.CAMERA)` and
`launchRequest()`. Once the permission is granted, the holder opens the camera on the next resume.
When `error.needsSettings` is true (`PermanentlyDenied`), only the system settings can grant it:
show a button that opens them.

### iOS: the app is killed when the camera opens

`Info.plist` lacks `NSCameraUsageDescription`, or `NSMicrophoneUsageDescription` for a recording
with audio. See [Installation](installation.md#ios).

### macOS desktop: the packaged app cannot open the camera or record sound

The bundle needs `NSCameraUsageDescription`, and `NSMicrophoneUsageDescription` for a recording with
audio; a signed build with the hardened runtime also needs the camera entitlement, and
`com.apple.security.device.audio-input` for audio. `./gradlew run` hides the problem because the
terminal holds the permissions. Without the usage description CameraK does not ask macOS at all: a
warning names the missing key, the permission stays `NotDetermined`, and a recording with audio fails
with `Permission(MICROPHONE, NotDetermined)`.

## The camera does not open

### `Error(NoCamera)`

No camera faces that way. Check `holder.capabilities.value.allLenses`.

### `Error(CameraInUse)` or `Error(Disconnected)`

Another app holds the camera, or it went away. Both are retryable: `holder.retry()`, or the default
error slot of `CameraKScreen`, which retries once.

### `Error(Unsupported(feature))`

The configuration asks for something the platform cannot do: `IMAGE_FORMAT` for HEIC on Android or
desktop, `PLATFORM_VERSION` on iOS below 16. `holder.capabilities` lists what is supported.

### Desktop: `Error(NativeLibraryMissing)`

The bytedeco natives for this platform are missing. Add them as the
[installation guide](installation.md#desktop-jvm) shows.

### The camera stays `Idle`

On Android and iOS the holder opens the camera only while the screen is started. If you pass
`lifecycleOwner = null` to `rememberCameraKStateHolder`, call `holder.start()` yourself.

### The camera reopened after a configuration change

A new `CameraConfiguration` builds a new holder. Build the configuration from remembered or saved
values, so a recomposition passes an equal one, and change the running camera with the holder's
commands instead.

## Preview

### Black preview

Check `cameraState`: the preview shows a frame only while the camera is `Ready`. A preview never
opens the camera itself. Of two previews of one holder on Android or iOS, only the newer shows the
camera, and the older shows it again once the newer leaves; desktop shows it in both.

### Overlay coordinates are off

The overlay is laid out over the image's content rectangle, not the whole preview box: draw in
its coordinates, and use `contentBounds` for its size; see
[CameraPreview](camera-k-screen.md#camerapreview).

## Capture

### `Failure(NotReady)`

The camera is not `Ready`: still starting, interrupted or failed. Disable the shutter until
`cameraState` is `Ready`.

### `Failure(Busy(CAPTURE))`

Three captures are already in flight. Disable the shutter while `uiState.isCapturing`.

### `Failure(Storage(kind))`

The file could not be written: `FULL`, `NOT_WRITABLE` or `NOT_FOUND`. Check `outputDirectory`.

### Photos do not appear in the gallery

Captures are app-owned files. Publish them with `MediaSaverPlugin` (`save(image)` or
`autoSave = true`).

## Flash, torch and zoom

`setFlashMode`, `setTorchMode` and `setZoom` return `Unsupported` for what the current camera does
not offer: most front cameras have no flash, and desktop has no flash, torch or zoom. Read
`capabilities.supportedFlashModes(cameraId)` and `holder.zoom` first.

## Recording

- `Failure(Permission(MICROPHONE, status))`: `enableAudio = true` without the microphone permission.
- `Failure(Unsupported(AUDIO))` on desktop: the machine has no microphone that records 16-bit audio.
- `Failure(Hardware)` on desktop with `enableAudio = true`: the microphone exists but did not open (in
  use, or refused by the system).
- A desktop recording whose sound is silent: on macOS the microphone was denied while the first
  recording ran (macOS gives silence until the answer), or on Windows "Let desktop apps access your
  microphone" is off.
- `Failure(Busy(LENS))` from a lens switch: switching is refused while recording.
- A recording ended on its own: collect `CameraKEvent.RecordingEnded` from `holder.events`; its
  `reason` says why.

## Plugins

### A plugin reports nothing

Check its `status`. `Failed(error)` names the failure, and `holder.events` carried a
`PluginFailed`. A frame reader that was attached after the holder was created binds frame analysis
late, on Android once and only between recordings; pass plugins at creation.

### Desktop OCR fails

Tesseract needs `eng.traineddata`. See [Plugins](plugins.md#desktop-language-data).

### The media saver fails with `Permission(GALLERY_ADD, status)`

The saver shows no prompt. Ask for `saver.galleryPermission` with `rememberCameraKPermissionState`.

## Getting Help

When you open an issue, include the CameraK version, the platform and OS version, the device, the
`CameraKError` you see (its type and `isRetryable`) and the log with `CameraKLogger.enabled = true`.
CameraK's log lines name operations, not your data, but check before you paste a platform
exception's message, which can contain a path.

- [GitHub Issues](https://github.com/Kashif-E/Kamera/issues)
- [GitHub Discussions](https://github.com/Kashif-E/Kamera/discussions)
