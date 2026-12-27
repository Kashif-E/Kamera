# Verification

Work down the list and stop at the first failure. Read the module and target names from the project;
`composeApp` and `desktop` below are examples.

## 1. Build and test

```bash
./gradlew :composeApp:assembleDebug                       # Android
./gradlew :composeApp:desktopTest                         # tests on the JVM target
./gradlew :composeApp:compileKotlinIosSimulatorArm64      # iOS sources, on any OS
./gradlew :composeApp:linkDebugFrameworkIosSimulatorArm64 # the iOS framework, on a Mac
```

Compiling for iOS is not enough: a missing SDK class appears only when the framework or the app links.

| Failure | Cause |
|---------|-------|
| `Could not find dev.kashifmehmood:...` | `mavenCentral()` is missing, or a 1.x artifact id |
| An "incompatible ABI version" for a klib | Kotlin is older than CameraK's |
| The manifest merge fails | `minSdk` is below 23 |
| `_OBJC_CLASS_$_UIViewLayoutRegion` undefined | Xcode is older than 26.3 |
| `onSuccess` or `toggleLens` unresolved | The extension's import is missing |
| D8 warns that it cannot parse Kotlin metadata | The Android Gradle Plugin is older than the Kotlin version. The debug build still works; test the minified release build |

## 2. Android, on a device or emulator

Google's [Android CLI](https://developer.android.com/tools/agents/android-cli) lets an agent see and drive
the app. It is optional: `adb` covers the same steps. Run `android <command> --help` first, since its
options change between versions.

```bash
android run :composeApp                    # build, install and launch
android layout                             # the screen as JSON: find buttons and their centres
android screen capture --output=camera.png # look at the preview
adb shell input tap <x> <y>                # press a control
adb logcat -d -t 500 AndroidRuntime:E '*:S'
```

Without the CLI: `./gradlew :composeApp:installDebug`, then `adb exec-out screencap -p > camera.png`.

Check in this order:

1. Fresh install: the app asks for the camera only after the button is pressed.
2. Deny, then allow. Deny twice: the settings button appears.
3. The preview shows a moving image. Look at the screenshot.
4. A capture succeeds, and its file exists:
   `adb shell run-as <applicationId> ls files/CameraK`.
5. Rotate, then go home and come back. The preview returns with no error.
6. Turn the permission off in the settings and reopen the app.

The emulator's cameras prove the wiring. They prove nothing about flash, torch, extra lenses, focus or
speed: those need a phone.

## 3. iOS

The simulator has no camera, so it shows `Error(NoCamera)`: a simulator run checks only that the app
links, starts and shows the error slot. On a phone, repeat the checks above, plus a phone call during the
preview, which must show the paused state and recover.

## 4. Desktop

```bash
./gradlew :composeApp:run
```

Open the camera screen: a passing build and passing tests do not show a missing desktop library. "Module with the
Main dispatcher is missing" means `kotlinx-coroutines-swing` is not on the classpath, and `NativeLibraryMissing` that
the natives for this machine are not. On Linux without a display, `xvfb-run ./gradlew :composeApp:run` works; with no
webcam the screen shows `NoCamera`. For macOS, test the packaged app
as well: the terminal already holds the permissions that a packaged app must ask for.

## 5. Features

| Feature | Check |
|---------|-------|
| Video | It plays, has its full length, and has sound when `enableAudio` is on |
| Video limits | Reaching `maxDuration` updates the UI without a stop |
| Scanner | A real code is read once, and a second code after it |
| OCR on desktop | `status` is not `Failed`: that means the language data is missing |
| Gallery | The saved photo is in the system gallery app |

## Report

List each target with what ran: built, tested, or seen working on which device. Name what was not checked.
