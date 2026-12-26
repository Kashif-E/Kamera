@file:OptIn(CameraKEngineApi::class)

package dev.kashifmehmood.camerak.controller

import dev.kashifmehmood.camerak.capabilities.CameraCapabilities
import dev.kashifmehmood.camerak.capabilities.LensInfo
import dev.kashifmehmood.camerak.enums.AspectRatio
import dev.kashifmehmood.camerak.enums.CameraDeviceType
import dev.kashifmehmood.camerak.enums.FlashMode
import dev.kashifmehmood.camerak.enums.ImageFormat
import dev.kashifmehmood.camerak.enums.TorchMode
import dev.kashifmehmood.camerak.frames.FrameFormat
import dev.kashifmehmood.camerak.utils.CameraKEngineApi
import dev.kashifmehmood.camerak.utils.CameraKLogger
import dev.kashifmehmood.camerak.video.VideoQuality
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow

private const val TAG = "CameraK"

/** AVCaptureFileOutput pauses from iOS 18. */
private const val PAUSE_RESUME_IOS = 18

/**
 * An iOS engine's [capabilities] (design §6.3): the lenses enumerated once at construction, their torch
 * modes and what each meters with, and what each camera bound so far reports through the photo output
 * (flash modes) and the device (image formats, recording qualities). Its state is kept under [lock].
 *
 * A camera reports FOCUS_POINT where it meters focus or exposure at a point, and exposure compensation
 * where its bias range holds more than one of CameraK's 1/3 EV indexes within ±2 EV (w13 Z-focus-ios).
 */
internal class EngineCapabilities(
    private val lock: EngineLock,
    private val generations: EngineGenerations,
    private val custom: CustomCameraController,
    private val osVersion: Int,
    private val enumerateLenses: () -> List<LensInfo>,
) {
    private val _capabilities = MutableStateFlow(CameraCapabilities.EMPTY)
    val capabilities: StateFlow<CameraCapabilities> = _capabilities.asStateFlow()

    /** Completes when the lenses are enumerated, or the engine closes or cannot run. */
    val enumerated = CompletableDeferred<Unit>()

    private var enumeratedLenses: List<LensInfo> = emptyList()
    private var torchModesById: Map<String, Set<TorchMode>> = emptyMap()

    /** What each camera meters with, by id: from the enumeration, and again when it is bound. */
    private val meteringById = mutableMapOf<String, Metering>()

    /** Each bound camera's flash modes, as the photo output reported them with that camera behind it. */
    private val boundFlashModes = mutableMapOf<String, Set<FlashMode>>()

    /** The image formats and recording qualities of the camera bound last; JPEG and PNG and none before. */
    private var boundImageFormats: Set<ImageFormat> = setOf(ImageFormat.JPEG, ImageFormat.PNG)
    private var boundVideoQualities: Set<VideoQuality> = emptySet()

    /** Whether the photo output could suppress the shutter sound with the camera bound last; false before. */
    private var boundSilentCapture: Boolean = false

    suspend fun enumerate() {
        val (lenses, torchModes) = try {
            val lenses = enumerateLenses()
            lenses to lenses.associate { it.id to torchModesOf(it) }
        } catch (e: Exception) {
            CameraKLogger.e(TAG, "enumerating the cameras failed; reporting none", e)
            emptyList<LensInfo>() to emptyMap()
        }
        val metering = try {
            lenses.mapNotNull { lens -> custom.findCameraById(lens.id)?.let { lens.id to Metering.of(it) } }.toMap()
        } catch (e: Exception) {
            CameraKLogger.e(TAG, "reading what the cameras meter with failed; reporting it once each is bound", e)
            emptyMap()
        }
        lock.locked {
            enumeratedLenses = lenses
            torchModesById = torchModes
            meteringById.putAll(metering)
        }
        publish()
        enumerated.complete(Unit)
    }

    /** The torch modes [lens]'s device supports; from its hasFlash when the device cannot be found. */
    private fun torchModesOf(lens: LensInfo): Set<TorchMode> {
        val device = custom.findCameraById(lens.id)
            ?: return if (lens.hasFlash) setOf(TorchMode.OFF, TorchMode.ON) else setOf(TorchMode.OFF)
        if (!device.hasTorch) return setOf(TorchMode.OFF)
        return setOf(TorchMode.OFF) + listOf(TorchMode.ON, TorchMode.AUTO)
            .filter { device.isTorchModeSupported(it.toAVCaptureTorchMode()) }
    }

    private fun publish() {
        val capabilities = lock.locked {
            if (generations.closedLocked) return
            capabilitiesOf(
                enumeratedLenses,
                torchModesById,
                boundFlashModes.toMap(),
                boundImageFormats,
                boundVideoQualities,
                meteringById.toMap(),
                boundSilentCapture,
            )
        }
        _capabilities.value = capabilities
    }

    /**
     * A lens's flash modes are the photo output's once the lens has been bound, and come from its
     * hasFlash before; its torch modes are its device's. The image formats and recording qualities are
     * the bound camera's.
     */
    private fun capabilitiesOf(
        lenses: List<LensInfo>,
        torchModes: Map<String, Set<TorchMode>>,
        boundFlash: Map<String, Set<FlashMode>>,
        imageFormats: Set<ImageFormat>,
        videoQualities: Set<VideoQuality>,
        metering: Map<String, Metering>,
        silentCapture: Boolean,
    ) = CameraCapabilities(
        allLenses = lenses,
        flashModes = lenses.associate {
            it.id to (
                boundFlash[it.id]
                    ?: if (it.hasFlash) setOf(FlashMode.OFF, FlashMode.AUTO, FlashMode.ON) else setOf(FlashMode.OFF)
                )
        },
        torchModes = lenses.associate { it.id to (torchModes[it.id] ?: setOf(TorchMode.OFF)) },
        // AVCaptureFileOutput pauses from iOS 18.
        supportsPauseResume = osVersion >= PAUSE_RESUME_IOS,
        // The qualities whose preset the bound camera delivers; none before the first bind.
        supportedVideoQualities = videoQualities,
        // AVCaptureMovieFileOutput records at its session preset's rate; no bitrate is applied (§6.3).
        supportsVideoBitrate = false,
        // 16:9 and 1:1 are crops of the full-resolution photo (StillWriter), so 1:1 is a true square.
        supportedAspectRatios = AspectRatio.entries.toSet(),
        // HEIC where the bound camera's photo output can encode HEVC.
        supportedImageFormats = imageFormats,
        // AVCaptureVideoDataOutput delivers CameraK's frames in 420f only (design §8).
        supportedAnalysisFormats = setOf(FrameFormat.YUV_420),
        supportsSquareCapture = true,
        focusPointCameras = metering.filterValues { it.focusPoint }.keys,
        exposureCompensationRanges = metering.mapNotNull { (id, of) -> of.exposureRange?.let { id to it } }.toMap(),
        exposureCompensationSteps = metering.filterValues { it.exposureRange != null }.mapValues { EXPOSURE_STEP_EV },
        // From iOS 18, where the bound camera's photo output allows it; not in regions that require the sound.
        supportsShutterSoundSuppression = silentCapture,
    )

    /**
     * Session queue, after [device] became the session's camera: its flash modes, image formats,
     * recording qualities and shutter sound suppression from the photo output and the device now behind it.
     */
    fun bind(device: CaptureDeviceOps) {
        val flash = custom.captureFlashModes.map { it.toFlashMode() }.toSet() + FlashMode.OFF
        val formats =
            setOf(ImageFormat.JPEG, ImageFormat.PNG) + listOfNotNull(ImageFormat.HEIC.takeIf { custom.canCaptureHeic })
        val qualities = boundQualities()
        val silent = custom.canSuppressShutterSound
        val metering = Metering.of(device)
        lock.locked {
            meteringById[device.uniqueId] = metering
            boundFlashModes[device.uniqueId] = flash
            boundImageFormats = formats
            boundVideoQualities = qualities
            boundSilentCapture = silent
        }
        publish()
    }

    /** The recording qualities the bound camera can deliver: those whose session preset it supports. */
    fun boundQualities(): Set<VideoQuality> {
        val device = custom.currentDevice ?: return emptySet()
        return VideoQuality.entries.filter { device.supportsSessionPreset(it.sessionPreset) }.toSet()
    }

    /** [device] as the enumeration lists it, or described from the device when the enumeration does not. */
    fun lensInfo(device: CaptureDeviceOps): LensInfo =
        capabilities.value.allLenses.firstOrNull { it.id == device.uniqueId } ?: LensInfo(
            id = device.uniqueId,
            deviceType = CameraDeviceType.DEFAULT,
            lens = device.lens(),
            minZoom = 1f,
            maxZoom = device.maxAvailableVideoZoomFactor.toFloat(),
            hasFlash = false,
            isLogical = false,
        )
}

/** What a camera meters with: a point of focus or exposure, and its exposure indexes. */
private class Metering(val focusPoint: Boolean, val exposureRange: IntRange?) {
    companion object {
        fun of(device: CaptureDeviceOps) = Metering(device.metersAtAPoint, device.exposureIndexes)
    }
}
