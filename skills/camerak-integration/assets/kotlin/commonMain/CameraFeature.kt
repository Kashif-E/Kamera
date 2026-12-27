// CameraK 2.0 starter screen. Copy it into your commonMain and change the package.
// CameraRoute asks for the permission, CameraScreen owns the camera, CameraControls draws over it.
package com.example.camera

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import dev.kashifmehmood.camerak.capture.CapturedImage
import dev.kashifmehmood.camerak.compose.CameraKScreen
import dev.kashifmehmood.camerak.compose.CameraPreviewScope
import dev.kashifmehmood.camerak.compose.rememberCameraKStateHolder
import dev.kashifmehmood.camerak.controls.cycleFlashMode
import dev.kashifmehmood.camerak.controls.toggleLens
import dev.kashifmehmood.camerak.enums.AspectRatio
import dev.kashifmehmood.camerak.enums.CameraLens
import dev.kashifmehmood.camerak.enums.FlashMode
import dev.kashifmehmood.camerak.error.CameraKError
import dev.kashifmehmood.camerak.permissions.CameraKPermission
import dev.kashifmehmood.camerak.permissions.PermissionStatus
import dev.kashifmehmood.camerak.permissions.rememberCameraKPermissionState
import dev.kashifmehmood.camerak.result.onFailure
import dev.kashifmehmood.camerak.result.onSuccess
import dev.kashifmehmood.camerak.state.CameraConfiguration
import dev.kashifmehmood.camerak.state.CameraKState
import dev.kashifmehmood.camerak.state.CameraKStateHolder
import kotlinx.coroutines.launch

// A top-level value, so no recomposition builds a new configuration: a changed one replaces the camera.
private val cameraConfiguration = CameraConfiguration {
    cameraLens = CameraLens.BACK
    aspectRatio = AspectRatio.RATIO_4_3
}

/**
 * The camera behind its permission.
 *
 * @param onPhoto Receives each photo, an app-owned file at [CapturedImage.path].
 * @param onOpenSettings Opens the app's page in the system settings, the only way back from a
 *   permanent denial. Null hides the button.
 */
@Composable
fun CameraRoute(
    onPhoto: (CapturedImage) -> Unit,
    modifier: Modifier = Modifier,
    onOpenSettings: (() -> Unit)? = null,
) {
    val permissions = rememberCameraKPermissionState(CameraKPermission.CAMERA)
    if (permissions.allGranted) {
        CameraScreen(onPhoto, modifier)
    } else {
        PermissionPrompt(
            status = permissions.statuses.getValue(CameraKPermission.CAMERA),
            onRequest = permissions::launchRequest,
            onOpenSettings = onOpenSettings,
            modifier = modifier,
        )
    }
}

@Composable
private fun PermissionPrompt(
    status: PermissionStatus,
    onRequest: () -> Unit,
    onOpenSettings: (() -> Unit)?,
    modifier: Modifier = Modifier,
) {
    Column(
        modifier.fillMaxSize().padding(24.dp),
        verticalArrangement = Arrangement.spacedBy(16.dp, Alignment.CenterVertically),
        horizontalAlignment = Alignment.CenterHorizontally,
    ) {
        when (status) {
            PermissionStatus.PermanentlyDenied -> {
                Text("Camera access is off. Turn it on in the system settings.")
                if (onOpenSettings != null) Button(onClick = onOpenSettings) { Text("Open settings") }
            }

            PermissionStatus.Restricted -> Text("Camera access is blocked on this device.")

            else -> {
                Text("The camera is needed to take photos.")
                Button(onClick = onRequest) { Text("Allow camera") }
            }
        }
    }
}

@Composable
private fun CameraScreen(onPhoto: (CapturedImage) -> Unit, modifier: Modifier = Modifier) {
    val holder = rememberCameraKStateHolder(cameraConfiguration)

    CameraKScreen(
        holder = holder,
        modifier = modifier.fillMaxSize(),
        loading = {
            Box(Modifier.fillMaxSize(), contentAlignment = Alignment.Center) { CircularProgressIndicator() }
        },
        error = { error, retry -> CameraFailure(error, retry) },
    ) {
        CameraControls(holder, onPhoto)
    }
}

@Composable
private fun CameraFailure(error: CameraKError, onRetry: () -> Unit) {
    Column(
        Modifier.fillMaxSize().padding(24.dp),
        verticalArrangement = Arrangement.spacedBy(16.dp, Alignment.CenterVertically),
        horizontalAlignment = Alignment.CenterHorizontally,
    ) {
        Text(cameraErrorMessage(error))
        if (error.isRetryable) Button(onClick = onRetry) { Text("Try again") }
    }
}

/** Drawn over the preview while the camera is Ready or Interrupted. */
@Composable
private fun CameraPreviewScope.CameraControls(holder: CameraKStateHolder, onPhoto: (CapturedImage) -> Unit) {
    val scope = rememberCoroutineScope()
    val state by holder.cameraState.collectAsStateWithLifecycle()
    val ui by holder.uiState.collectAsStateWithLifecycle()
    val capabilities by holder.capabilities.collectAsStateWithLifecycle()
    var failure by remember { mutableStateOf<CameraKError?>(null) }

    val ready = state == CameraKState.Ready
    val hasFlash = ui.cameraId?.let { FlashMode.ON in capabilities.supportedFlashModes(it) } ?: false
    val hasBothLenses = CameraLens.entries.all { capabilities.lenses(it).isNotEmpty() }

    if (state is CameraKState.Interrupted) Text("Camera paused", Modifier.align(Alignment.Center))

    Column(
        Modifier.align(Alignment.BottomCenter).padding(24.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
    ) {
        failure?.let { Text(cameraErrorMessage(it)) }
        Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
            if (hasFlash) {
                Button(onClick = { scope.launch { holder.cycleFlashMode() } }, enabled = ready) {
                    Text("Flash ${ui.flashMode?.name.orEmpty().lowercase()}")
                }
            }
            Button(
                onClick = {
                    scope.launch {
                        failure = null
                        holder.capture().onSuccess(onPhoto).onFailure { failure = it }
                    }
                },
                enabled = ready && !ui.isCapturing,
            ) { Text(if (ui.isCapturing) "Saving" else "Capture") }
            if (hasBothLenses) {
                Button(onClick = { scope.launch { holder.toggleLens() } }, enabled = ready) { Text("Switch") }
            }
        }
    }
}

/** What to tell the user. Never show or log `error.cause`: its message can hold a file path. */
internal fun cameraErrorMessage(error: CameraKError): String = when (error) {
    is CameraKError.Permission -> when (error.permission) {
        CameraKPermission.CAMERA -> "Camera permission is needed."
        CameraKPermission.MICROPHONE -> "Microphone permission is needed to record sound."
        CameraKPermission.GALLERY_ADD -> "Permission to save to the gallery is needed."
    }
    is CameraKError.CameraInUse -> "Another app is using the camera."
    is CameraKError.NoCamera -> "This device has no matching camera."
    is CameraKError.CameraDisabled -> "The camera is turned off on this device."
    is CameraKError.Storage -> "The file could not be saved. Check the free space."
    else -> if (error.isRetryable) "The camera failed. Try again." else "The camera is not available."
}
