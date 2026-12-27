// Tests over camerak-testing's scripted camera: no device. Copy into your commonTest and change the package.
package com.example.camera

import dev.kashifmehmood.camerak.capture.CapturedImage
import dev.kashifmehmood.camerak.error.CameraKError
import dev.kashifmehmood.camerak.error.StorageFailure
import dev.kashifmehmood.camerak.permissions.CameraKPermission
import dev.kashifmehmood.camerak.permissions.PermissionStatus
import dev.kashifmehmood.camerak.result.CameraKResult
import dev.kashifmehmood.camerak.state.CameraKState
import dev.kashifmehmood.camerak.testing.FakeCameraEngine
import dev.kashifmehmood.camerak.testing.FakeCaptures
import dev.kashifmehmood.camerak.testing.FakePermissionChecker
import dev.kashifmehmood.camerak.testing.fakeCameraKStateHolder
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertIs

@OptIn(ExperimentalCoroutinesApi::class)
class CameraFeatureTest {
    @Test
    fun aCaptureReturnsItsFile() = runTest {
        val fake = FakeCameraEngine()
        fake.captureResult = { CameraKResult.Success(FakeCaptures.image(path = "/fake/a.jpg")) }
        val holder = fakeCameraKStateHolder(fake = fake)
        holder.start()
        runCurrent()

        val photo = assertIs<CameraKResult.Success<CapturedImage>>(holder.capture()).value

        assertEquals("/fake/a.jpg", photo.path)
    }

    @Test
    fun aFailedCaptureHasAMessageForTheUser() = runTest {
        val fake = FakeCameraEngine()
        fake.captureResult = { CameraKResult.Failure(CameraKError.Storage(StorageFailure.FULL)) }
        val holder = fakeCameraKStateHolder(fake = fake)
        holder.start()
        runCurrent()

        val failure = assertIs<CameraKResult.Failure>(holder.capture())

        assertEquals("The photo could not be saved. Check the free space.", cameraErrorMessage(failure.error))
    }

    @Test
    fun theCameraOpensOnceThePermissionIsGranted() = runTest {
        val checker = FakePermissionChecker(PermissionStatus.Denied(shouldShowRationale = false))
        val holder = fakeCameraKStateHolder(permissionChecker = checker)
        holder.start()
        runCurrent()
        val blocked = assertIs<CameraKState.Error>(holder.cameraState.value)
        assertIs<CameraKError.Permission>(blocked.error)

        checker.setStatus(CameraKPermission.CAMERA, PermissionStatus.Granted)
        holder.recheckPermission()
        runCurrent()

        assertEquals<CameraKState>(CameraKState.Ready, holder.cameraState.value)
    }
}
