package dev.kashifmehmood.camerak.controller

import kotlin.test.Test
import kotlin.test.assertFalse
import kotlin.test.assertTrue

/**
 * javacv's FFmpegFrameRecorder up to 1.5.14 reads `AVCodec.supported_framerates()`, which the FFmpeg 9
 * bindings of bytedeco 1.5.15 no longer have (#209): the recorder links when the bindings still have it
 * or javacv is newer than 1.5.14, and not otherwise, an unknown javacv included.
 */
class DesktopRecorderLinkTest {
    @Test
    fun bindingsWithTheFrameRateListLinkAnyJavacv() {
        assertTrue(ffmpegRecorderLinks(javacvVersion = "1.5.12", bindingsHaveFrameRates = true))
        assertTrue(ffmpegRecorderLinks(javacvVersion = null, bindingsHaveFrameRates = true))
    }

    @Test
    fun ffmpeg9BindingsNeedAJavacvNewerThan1514() {
        assertFalse(ffmpegRecorderLinks(javacvVersion = "1.5.12", bindingsHaveFrameRates = false))
        assertFalse(ffmpegRecorderLinks(javacvVersion = "1.5.14", bindingsHaveFrameRates = false))
        assertTrue(ffmpegRecorderLinks(javacvVersion = "1.5.15", bindingsHaveFrameRates = false))
        assertTrue(ffmpegRecorderLinks(javacvVersion = "1.5.15-SNAPSHOT", bindingsHaveFrameRates = false))
        assertTrue(ffmpegRecorderLinks(javacvVersion = "1.6", bindingsHaveFrameRates = false))
    }

    @Test
    fun anUnknownJavacvOnFfmpeg9BindingsDoesNotLink() {
        assertFalse(ffmpegRecorderLinks(javacvVersion = null, bindingsHaveFrameRates = false))
        assertFalse(ffmpegRecorderLinks(javacvVersion = "unknown", bindingsHaveFrameRates = false))
    }
}
