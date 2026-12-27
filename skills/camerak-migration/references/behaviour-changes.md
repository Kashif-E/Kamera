# Behaviour that changed without a compile error

Each row is a place where a migrated app can build and act differently. "Section" is a section of
[migration-guide.md](migration-guide.md).

| Area | 1.x | 2.0 | To keep the old behaviour | Section |
|------|-----|-----|---------------------------|---------|
| Video sound | `enableAudio` was on by default | Off by default | Set `enableAudio = true` and ask for the microphone | 8 |
| Photos in the gallery | Went to `Directory.PICTURES` by default | Private files | Add `MediaSaverPlugin` with `autoSave = true`, or call `save(image)` | 9 |
| Videos in the gallery | Went to the public Movies folder or Photos by default | Private files; `autoSave` does not cover them | Call `save(video)` after `stopRecording()` and on `RecordingEnded` | 9 |
| Gallery permission | Requested by the app or the system during the save | The saver never prompts; without the permission a save fails | Ask for `CameraKPermission.GALLERY_ADD` where `saver.galleryPermission` is not null | 9 |
| Folder of private files, Android | `getExternalFilesDir(null)/CameraK` | `filesDir/CameraK` | Read old files from the old folder; nothing is moved | 9 |
| Permission prompt | Appeared when the screen did | Appears only when the app asks | Call `launchRequest()` from a button | 11 |
| Default lens on desktop | `BACK` | The system's default camera | Leave it unset. An explicit `BACK` still opens a webcam | 13 |
| Failures of `captureImage()` | Arrived as `CaptureFailed` events | Returned by `capture()` | Handle `onFailure` | 5 |
| Commands before the camera is ready | Ignored | `Failure(NotReady)` | Enable buttons only while `Ready` | 5 |
| `uiState` | Showed what was asked for | Shows what the hardware reports | Draw from `uiState`; expect a short delay | 6 |
| Flash cycle | OFF, ON, AUTO | OFF, AUTO, ON, skipping what the camera lacks | Call `setFlashMode` in your own order | 5 |
| Events after the fact | Failures and results came as events | Only `RecordingEnded` and `PluginFailed` are events | Use command results, `captures` and plugin `results` | 15 |
| Recording ends | Several events | `RecordingEnded` only when the app did not stop it | Handle both `stopRecording()` and `RecordingEnded` | 8 |
| Lens switch while recording | Ignored, with a log line | `Failure(Busy(LENS))` | Disable the button | 8 |
| QR codes | Reported on the first read, then again on later reads | Reported after two matching reads, then at most once per second | Set `confirmations = 1` for the first read. Remove the app's own de-duplication if `dedupeWindow` covers it | 10 |
| QR result | `String` | `Barcode`; `rawValue` can be null | Skip a null value | 10 |
| OCR | A channel: one reader took each text | A flow: every collector gets each text | Collect once if a text must be handled once | 10 |
| Plugins | Started and stopped with a scope and handles | Run while the camera is ready | Use `pause()` and `resume()` | 10 |
| Rotation on Android | Rebuilt the camera | Keeps the camera and the recording | Remove code that saved and restored it | 12 |
| `RATIO_9_16` on desktop | Cropped a tall strip | The same frame as `RATIO_16_9` | Crop for display | 13 |
| Interruption, such as a call | No state for it | The `Interrupted` state, then recovery | Show a paused overlay | 4 |
| Loading and error screens | Built-in text | Empty slots | Pass your own | 3 |

## Leftovers to remove

- An uncapped `WRITE_EXTERNAL_STORAGE` permission. Cap it with `android:maxSdkVersion="28"` if the saver is
  used, and delete it if not.
- `RECORD_AUDIO` and `NSMicrophoneUsageDescription`, if no video has sound.
- R8 rules for `com.kashif`.
- A `com/kashif/ocrPlugin/tessdata` resource folder. Section 2 has its new place.
- Retry code that ran after a permission grant. The holder opens the camera on the next resume.
