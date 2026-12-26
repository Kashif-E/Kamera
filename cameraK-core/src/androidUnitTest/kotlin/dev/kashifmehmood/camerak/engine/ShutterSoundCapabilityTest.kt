@file:OptIn(CameraKEngineApi::class)

package dev.kashifmehmood.camerak.engine

import dev.kashifmehmood.camerak.utils.CameraKEngineApi
import kotlinx.coroutines.test.runTest
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import kotlin.test.assertEquals
import kotlin.test.assertFalse

/**
 * CameraX plays no shutter sound, so an Android capture is silent (#212) unless the region requires
 * the sound (CameraInfo.mustPlayShutterSound, as in Japan and Korea), where playing one is the app's
 * duty and the capabilities say a silent capture is not allowed. A failed read claims nothing.
 */
@RunWith(RobolectricTestRunner::class)
class ShutterSoundCapabilityTest {
    @Test
    fun capturesAreSilentUnlessTheRegionRequiresTheSound() = runTest {
        for (required in listOf(false, true)) {
            val platform = FakeAndroidPlatform()
            platform.backend.shutterSoundRequired = { required }
            val engine = platform.engine(testScheduler)
            platform.settle(testScheduler)

            assertEquals(
                !required,
                engine.capabilities.value.supportsShutterSoundSuppression,
                "where the region ${if (required) "requires" else "does not require"} the sound",
            )
            engine.closeAndJoin()
        }
    }

    @Test
    fun aFailedReadClaimsNoSilentCapture() = runTest {
        val platform = FakeAndroidPlatform()
        platform.backend.shutterSoundRequired = { throw RuntimeException("no camera service") }
        val engine = platform.engine(testScheduler)
        platform.settle(testScheduler)

        assertFalse(engine.capabilities.value.supportsShutterSoundSuppression)
        engine.closeAndJoin()
    }
}
