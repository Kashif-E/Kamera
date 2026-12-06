package dev.kashifmehmood.camerak.controller

import dev.kashifmehmood.camerak.internal.rotation.camerak_rotation_coordinator
import kotlinx.cinterop.ExperimentalForeignApi
import platform.AVFoundation.AVCaptureVideoPreviewLayer
import platform.Foundation.NSNumber
import platform.Foundation.valueForKey
import platform.darwin.NSObject

/**
 * The angles `AVCaptureDevice.RotationCoordinator` gives for one camera and one preview layer, iOS 17
 * and later (design §2.4). Closing it stops reporting preview angles.
 */
internal interface RotationSource : AutoCloseable {
    /** Degrees a photo or movie connection turns to keep the horizon level. */
    val captureAngle: Double

    /** Degrees the preview layer's connection turns to show the scene upright in its interface. */
    val previewAngle: Double
}

/** Makes [RotationSource]s; the engine's seam over the coordinator, which the simulator cannot drive. */
internal fun interface RotationSourceFactory {
    /**
     * The coordinator of [device] and [previewLayer], which calls [onPreviewAngle], from whatever
     * thread reports it, with each new preview angle; null when [device] is not an AVFoundation camera.
     */
    fun make(
        device: CaptureDeviceOps,
        previewLayer: AVCaptureVideoPreviewLayer?,
        onPreviewAngle: (Double) -> Unit,
    ): RotationSource?
}

/**
 * The production factory: AVCaptureDevice.RotationCoordinator over the camera's AVCaptureDevice, its
 * preview angle observed by key-value observing. iOS 17 and later only; the engine never calls it below.
 *
 * Kotlin never names the coordinator's class: Kotlin/Native links a named class strongly, and dyld then
 * refuses to load the app on iOS 16, where the class does not exist (#207). The rotation cinterop makes
 * it behind @available, which links it weakly, and the angles are read by key-value coding.
 */
internal object CoordinatorRotationSources : RotationSourceFactory {
    @OptIn(ExperimentalForeignApi::class)
    override fun make(
        device: CaptureDeviceOps,
        previewLayer: AVCaptureVideoPreviewLayer?,
        onPreviewAngle: (Double) -> Unit,
    ): RotationSource? {
        val camera = (device as? AVCaptureDeviceOps)?.device ?: return null
        val coordinator = camerak_rotation_coordinator(camera, previewLayer) ?: return null
        val observation = observeKeyPaths(coordinator, listOf(PREVIEW_ANGLE)) {
            onPreviewAngle(coordinator.angle(PREVIEW_ANGLE))
        }
        return object : RotationSource {
            override val captureAngle: Double get() = coordinator.angle(CAPTURE_ANGLE)
            override val previewAngle: Double get() = coordinator.angle(PREVIEW_ANGLE)

            override fun close() = observation.close()
        }
    }

    private fun NSObject.angle(key: String): Double = (valueForKey(key) as NSNumber).doubleValue

    private const val CAPTURE_ANGLE = "videoRotationAngleForHorizonLevelCapture"
    private const val PREVIEW_ANGLE = "videoRotationAngleForHorizonLevelPreview"
}
