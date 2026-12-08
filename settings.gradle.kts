
rootProject.name = "CameraCompose"
enableFeaturePreview("TYPESAFE_PROJECT_ACCESSORS")
pluginManagement {
    // The convention plugins every published module applies (camerak.kmp-library, camerak.publish).
    includeBuild("build-logic")
    repositories {
        google {
            content {
                includeGroupByRegex("com\\.android.*")
                includeGroupByRegex("com\\.google.*")
                includeGroupByRegex("androidx.*")
                includeGroupByRegex("android.*")
            }
        }
        gradlePluginPortal()
        mavenCentral()
    }
}

dependencyResolutionManagement {
    repositories {
        google {
            content {
                includeGroupByRegex("com\\.android.*")
                includeGroupByRegex("com\\.google.*")
                includeGroupByRegex("androidx.*")
                includeGroupByRegex("android.*")
            }
        }
        mavenCentral()
        // -Pcamerak.bytedecoSnapshot: the desktop tests run on what camerak-windows-arm64 pins (#209).
        if (providers.gradleProperty("camerak.bytedecoSnapshot").isPresent) {
            maven("https://central.sonatype.com/repository/maven-snapshots/") {
                mavenContent {
                    snapshotsOnly()
                    includeGroup("org.bytedeco")
                }
            }
        }
    }
}
include(":cameraK-core")
include(":cameraK")
include(":cameraK-testing")
include(":Sample")
include(":ImageSaverPlugin")
include(":qrScannerPlugin")
include(":analyzerPlugin")

include("ocrPlugin")
// camerak-ocr-tessdata-eng, the desktop OCR model as a resource jar (the root build's resourceModules).
include(":ocrTessdata")
include(":cameraKScreenshotTests")
include(":camerak-bom")
// camerak-windows-arm64, the opt-in platform on bytedeco's 1.5.15 snapshots (the root build's platformModules).
include(":camerak-windows-arm64")
// The release gate's Macrobenchmark over the Sample app; built by verify.sh, run on a device by the maintainer.
include(":benchmark")
