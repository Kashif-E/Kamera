@file:OptIn(dev.kashifmehmood.camerak.utils.CameraKEngineApi::class)

package dev.kashifmehmood.camerak.controller

import dev.kashifmehmood.camerak.engine.contract.AppleEngineDriver
import dev.kashifmehmood.camerak.result.CameraKResult
import platform.AVFoundation.AVCapturePhotoSettings
import kotlin.test.AfterTest
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFalse
import kotlin.test.assertTrue

/**
 * `suppressShutterSound` asks the photo output for a silent capture (#212): from iOS 18, where
 * AVCapturePhotoSettings has shutterSoundSuppressionEnabled, and only while the output reports it can
 * (not in a region that requires the sound). Setting it on an output that cannot raises an exception
 * Kotlin cannot catch, and before iOS 18 neither selector exists, so the output is never asked there.
 * The capabilities report what the bound camera's output can do.
 */
class ShutterSoundSuppressionTest {
    private val rigs = mutableListOf<CaptureRig>()

    @AfterTest
    fun tearDown() = rigs.forEach { it.tearDown() }

    private fun rig(suppress: Boolean, os: Int, suppressible: Boolean) =
        CaptureRig(suppressShutterSound = suppress, osVersion = os).also {
            it.capturer.shutterSoundSuppressible = suppressible
            rigs += it
        }

    // shutterSoundSuppressionEnabled reads only from iOS 18; the simulator's runtime has it.
    private val AVCapturePhotoSettings.silent: Boolean get() = shutterSoundSuppressionEnabled

    @Test
    fun anOutputThatCanSuppressItCapturesSilentlyWhenAsked() {
        val rig = rig(suppress = true, os = 18, suppressible = true)
        rig.start()
        drainSessionThenMain(rig.custom)

        val (_, request) = rig.capture()
        assertTrue(request.settings.silent, "the capture plays the shutter sound")
        val prepared = rig.capturer.prepareCalls.last { it.isNotEmpty() }.single()
        assertTrue(prepared.silent, "the output was prepared for captures that play the sound")
    }

    @Test
    fun anOutputThatCannotSuppressItKeepsTheSound() {
        val rig = rig(suppress = true, os = 18, suppressible = false)
        rig.start()

        val (_, request) = rig.capture()
        assertFalse(request.settings.silent, "the sound was suppressed on an output that cannot suppress it")
    }

    @Test
    fun capturesKeepTheSoundUnlessAsked() {
        val rig = rig(suppress = false, os = 18, suppressible = true)
        rig.start()

        val (_, request) = rig.capture()
        assertFalse(request.settings.silent, "the sound was suppressed though the configuration did not ask")
    }

    @Test
    fun beforeIos18TheOutputIsNeverAsked() {
        val rig = rig(suppress = true, os = 17, suppressible = true)
        rig.start()

        val (_, request) = rig.capture()
        assertEquals(0, rig.capturer.shutterSoundSuppressionReads, "iOS 17 has no shutterSoundSuppressionSupported")
        assertFalse(rig.engine.capabilities.value.supportsShutterSoundSuppression, "claimed on iOS 17")
        // The settings were not touched; reading them back needs the simulator's newer runtime only.
        assertFalse(request.settings.silent, "the sound was suppressed on iOS 17")
    }

    @Test
    fun theCapabilityIsWhatTheBoundOutputCanDo() {
        for (suppressible in listOf(true, false)) {
            val driver = AppleEngineDriver(osVersion = 18)
            driver.photoCapturer.shutterSoundSuppressible = suppressible
            driver.runCase {
                val engine = driver.createEngine()
                driver.settle()
                assertFalse(engine.capabilities.value.supportsShutterSoundSuppression, "claimed before the first bind")

                assertEquals(CameraKResult.Success(Unit), engine.start(backCamera()))
                driver.settle()
                assertEquals(
                    suppressible,
                    engine.capabilities.value.supportsShutterSoundSuppression,
                    "with an output that ${if (suppressible) "can" else "cannot"} suppress the sound",
                )
                engine.close()
            }
        }
    }
}
