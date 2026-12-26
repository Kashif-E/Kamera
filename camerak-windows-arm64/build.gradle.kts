// camerak-windows-arm64: opt-in, for desktop apps that run on Windows on ARM (#209). bytedeco builds
// FFmpeg and JavaCPP for windows-arm64 only from its 1.5.15 train, which is published as snapshots so
// far, and the libraries stay on the released train. This platform pins the app's javacpp and ffmpeg
// bindings to those snapshots, so the app can add their windows-arm64 natives, and javacv to its 1.5.15
// snapshot, whose recorder starts on FFmpeg 9 (bytedeco/javacv#2392; 1.5.14's cannot). It goes away
// once bytedeco releases 1.5.15. Unpublished: Maven Central refuses a release whose POM pins snapshots, so
// apps pin the same versions themselves (installation guide, "Windows on ARM"), and CameraK's desktop
// tests use it under -Pcamerak.bytedecoSnapshot.
plugins {
    `java-platform`
}

dependencies {
    constraints {
        api("org.bytedeco:javacv") {
            version {
                strictly(
                    libs.versions.bytedecoSnapshot.javacv
                        .get(),
                )
            }
            because("javacv 1.5.14's recorder calls FFmpeg methods the 1.5.15 bindings removed")
        }
        api("org.bytedeco:javacpp") {
            version {
                strictly(
                    libs.versions.bytedecoSnapshot.javacpp
                        .get(),
                )
            }
            because("bytedeco publishes windows-arm64 natives only from its 1.5.15 snapshots")
        }
        api("org.bytedeco:ffmpeg") {
            version {
                strictly(
                    libs.versions.bytedecoSnapshot.ffmpeg
                        .get(),
                )
            }
            because("bytedeco publishes windows-arm64 natives only from its 1.5.15 snapshots")
        }
    }
}
