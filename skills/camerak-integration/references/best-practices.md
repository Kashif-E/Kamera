# Best practices

What to check when you write or review CameraK 2.x code.

## Ownership and lifecycle

- One holder per camera. Create it where the screen starts and pass it down; never create a second one
  to read state.
- `rememberCameraKStateHolder` keeps the holder in a ViewModel, starts it at STARTED, stops it below,
  re-checks the permission on resume and closes it with the screen. Code that also calls `start()` or
  `stop()` fights it. Pass `lifecycleOwner = null` when the app must drive the camera itself.
- Outside Compose, whoever creates the holder closes it: `bindToLifecycle(lifecycle)`, then `close()`.
- Show the preview while `cameraState` is `Ready` or `Interrupted`. `CameraKScreen` does both.

## Configuration

- Build `CameraConfiguration` from constants, `remember` or saved settings. A value computed anew in
  composition reopens the camera on every change.
- Set only what the feature needs. A value the camera cannot honour fails the start with `Unsupported`.
- `AspectRatio.RATIO_1_1` re-encodes every photo on Android. Capture 4:3 and crop for display.

## State

- Draw controls from `uiState`, `zoom`, `capabilities` and `recordingState`. They report what the
  hardware did. Keep no copy of "flash is on" in the UI.
- `CameraKState`, `RecordingState` and `CameraKResult` are closed: write the `when` without `else`, so a new
  case is a compile error. `CameraKError` is closed too, but an `else` that reads `isRetryable` is fine for
  the errors that get no message of their own. `CameraKEvent` is open and needs an `else`.
- Collect with `collectAsStateWithLifecycle()`.
- `captures`, `events` and plugin `results` do not replay. Start collecting before the first event.

## Commands and errors

- Launch commands from the UI's coroutine scope and handle `onFailure`. A capture whose scope is
  cancelled still writes its file and emits it on `captures`: collect that where losing a photo matters.
- Disable the shutter unless the camera is `Ready` and `uiState.isCapturing` is false.
- Lens switches fail with `Busy` while recording. Disable the button.
- Map each error the user can act on to plain words. Do not show the error's class name.

## Permissions

- Ask from a user action, with a sentence that says why. Ask for the microphone when the user turns
  sound on, not together with the camera.
- Sound is off by default. `enableAudio = true` needs the permission, or the recording does not start.
- After a permanent denial only the system settings can help. Offer that button and no other.

## Privacy

- Captures and recordings are app-private files that device backups include. Exclude the folder when the
  content is sensitive: [configuration.md](configuration.md#backups).
- Delete files the app no longer needs, for instance after an upload or a gallery save. CameraK never
  deletes a finished capture; its `path` works with kotlinx-io's `SystemFileSystem.delete(Path(path))`.
- A QR code can hold any text. Check the scheme and host before you open a URL.
- `CameraKLogger` is off by default and logs no path or recognized value. Its `throwable` can: scrub it
  before you send it to a crash reporter.

## Performance

- Set the lowest `maxFps` and the smallest `region` or `maxDimension` that works. `pause()` a scanner once
  it has its result.
- A frame is borrowed for the length of the callback. Copy what you need, or `retain()` and close it.
- Pass frame plugins when you create the holder. One attached later makes Android rebind the camera.
- Call `prepareRecording(config)` when a recording screen opens, so the first start does not rebind.
- Decode a photo for display off the main thread and at the size it is shown.

## Accessibility and layout

- Give `CameraPreview` a `contentDescription` and every icon-only control a label.
- `Modifier.keepUpright()` turns controls on a screen locked to portrait.
- Draw overlays inside the content slot. Its coordinates are the image's, not the whole preview box's.

## Open the system settings

`CameraRoute` in the template takes `onOpenSettings`. One way to supply it:

```kotlin
// commonMain
@Composable
expect fun rememberAppSettingsOpener(): (() -> Unit)?
```

```kotlin
// androidMain
@Composable
actual fun rememberAppSettingsOpener(): (() -> Unit)? {
    val context = LocalContext.current
    return remember(context) {
        {
            val page = Uri.fromParts("package", context.packageName, null)
            context.startActivity(
                Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, page).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK),
            )
        }
    }
}
```

```kotlin
// iosMain
@Composable
actual fun rememberAppSettingsOpener(): (() -> Unit)? = {
    NSURL.URLWithString(UIApplicationOpenSettingsURLString)?.let { url ->
        UIApplication.sharedApplication.openURL(url, options = emptyMap<Any?, Any?>(), completionHandler = null)
    }
}
```

```kotlin
// desktopMain: only macOS has a camera permission
@Composable
actual fun rememberAppSettingsOpener(): (() -> Unit)? {
    if (!System.getProperty("os.name").orEmpty().startsWith("Mac")) return null
    return { Desktop.getDesktop().browse(URI("x-apple.systempreferences:com.apple.preference.security?Privacy_Camera")) }
}
```

The permission is read again when the app resumes, so coming back from the settings opens the camera with
no extra code.

## Release builds

CameraK ships no R8 keep rules. Test capture and every plugin in a minified build before release. If one
fails inside CameraK, keep `dev.kashifmehmood.camerak.**` and report it.
