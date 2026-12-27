package dev.kashifmehmood.camerak.video

import kotlin.time.Duration

/**
 * Immutable configuration for video recording sessions, built with the `VideoConfiguration { }` DSL.
 *
 * Every field the block leaves unset takes its default; [copy] builds a changed copy.
 *
 * @property quality Resolution and bitrate preset. Left unset it is FHD, and a camera that cannot record
 *                  FHD records the nearest quality it can, the next lower one first. A quality the app
 *                  sets is recorded as set, or the recording fails with `Unsupported(VIDEO_QUALITY)`.
 * @property enableAudio Whether to record microphone audio (AAC). Off unless the app asks: with it on, a
 *                        recording needs the microphone permission. Desktop records the default
 *                        microphone, and fails with `Unsupported(AUDIO)` on a machine with none.
 * @property maxDuration The longest the recording may run; null means unlimited. The platform stops
 *                        the recording at it and keeps the file.
 * @property outputDirectory The directory the video file is written to, used as given. Null uses
 *                           `CameraConfiguration.outputDirectory`, else the platform's app-owned
 *                           default:
 *                           - Android: `filesDir/CameraK`.
 *                           - iOS: `Documents/CameraK`.
 *                           - Desktop: `~/Movies/CameraK` on macOS, `~/Videos/CameraK` on Linux and Windows.
 *                           Nothing checks that a directory given here is app-owned. No recording
 *                           reaches MediaStore, the media scanner or Photos.
 * @property filePrefix Prefix for the generated filename: 1 to 64 characters from `A-Z a-z 0-9 . _ -`,
 *                     and not `.` or `..`, so it can never name another directory.
 * @property maxFileSizeBytes The largest the file may grow; null means unlimited. The platform stops
 *                           the recording when the file reaches it and keeps the file.
 * @throws IllegalArgumentException from the builder if [maxDuration] or [maxFileSizeBytes] is
 *   negative, or [filePrefix] is not a valid prefix.
 *
 * @sample dev.kashifmehmood.camerak.samples.videoConfigurationSample
 */
public class VideoConfiguration private constructor(builder: Builder) {
    public val quality: VideoQuality = builder.quality
    public val enableAudio: Boolean = builder.enableAudio
    public val maxDuration: Duration? = builder.maxDuration
    public val outputDirectory: String? = builder.outputDirectory
    public val filePrefix: String = builder.filePrefix
    public val maxFileSizeBytes: Long? = builder.maxFileSizeBytes

    /** Whether the app set [quality]; one left at its default gives way to what the camera records. */
    internal val qualityChosen: Boolean = builder.qualityChosen

    /** A copy with the fields [block] sets; every other field keeps this configuration's value. */
    public fun copy(block: Builder.() -> Unit): VideoConfiguration = Builder(this).apply(block).build()

    private fun fields(): List<Pair<String, Any?>> = listOf(
        "quality" to quality,
        "enableAudio" to enableAudio,
        "maxDuration" to maxDuration,
        "outputDirectory" to outputDirectory,
        "filePrefix" to filePrefix,
        "maxFileSizeBytes" to maxFileSizeBytes,
    )

    override fun equals(other: Any?): Boolean =
        other is VideoConfiguration && fields() == other.fields() && qualityChosen == other.qualityChosen

    override fun hashCode(): Int = 31 * fields().hashCode() + qualityChosen.hashCode()

    override fun toString(): String =
        fields().joinToString(prefix = "VideoConfiguration(", postfix = ")") { (name, value) ->
            if (name == "quality" && !qualityChosen) "$name=$value (default)" else "$name=$value"
        }

    /** The DSL's receiver: one property per field, each starting at the default or at the copied value. */
    public class Builder internal constructor(from: VideoConfiguration?) {
        public var quality: VideoQuality = from?.quality ?: VideoDefaults.QUALITY
            set(value) {
                field = value
                qualityChosen = true
            }
        internal var qualityChosen: Boolean = from?.qualityChosen ?: false
        public var enableAudio: Boolean = from?.enableAudio ?: VideoDefaults.ENABLE_AUDIO
        public var maxDuration: Duration? = if (from != null) from.maxDuration else VideoDefaults.MAX_DURATION
        public var outputDirectory: String? =
            if (from != null) from.outputDirectory else VideoDefaults.OUTPUT_DIRECTORY
        public var filePrefix: String = from?.filePrefix ?: VideoDefaults.FILE_PREFIX
        public var maxFileSizeBytes: Long? =
            if (from != null) from.maxFileSizeBytes else VideoDefaults.MAX_FILE_SIZE_BYTES

        internal fun build(): VideoConfiguration {
            val duration = maxDuration
            require(duration == null || !duration.isNegative()) {
                "maxDuration must be null (unlimited) or not negative, was $duration"
            }
            val size = maxFileSizeBytes
            require(size == null || size >= 0L) {
                "maxFileSizeBytes must be null (unlimited) or not negative, was $size"
            }
            require(FILE_PREFIX.matches(filePrefix) && filePrefix != "." && filePrefix != "..") {
                "filePrefix must be 1 to 64 characters from A-Z a-z 0-9 . _ - and not . or .."
            }
            return VideoConfiguration(this)
        }

        private companion object {
            val FILE_PREFIX = Regex("[A-Za-z0-9._-]{1,64}")
        }
    }
}

/** A video configuration with the fields [block] sets and the defaults for the rest. */
public fun VideoConfiguration(block: VideoConfiguration.Builder.() -> Unit = {}): VideoConfiguration =
    VideoConfiguration.Builder(null).apply(block).build()

/**
 * The named-argument factory, kept only so a 1.x call gets the rewrite to the DSL. It does not
 * compile. It takes 1.x's `maxDurationMs` beside `maxDuration`, so both kinds of call land here.
 */
@Deprecated(
    message = "VideoConfiguration is built with its DSL in 2.0: VideoConfiguration { quality = VideoQuality.HD }. " +
        "maxDurationMs is maxDuration, a Duration; 0 for unlimited is null.",
    replaceWith = ReplaceWith(
        "VideoConfiguration { this.quality = quality; this.enableAudio = enableAudio; " +
            "this.maxDuration = maxDuration; this.outputDirectory = outputDirectory; " +
            "this.filePrefix = filePrefix; this.maxFileSizeBytes = maxFileSizeBytes }",
    ),
    level = DeprecationLevel.ERROR,
)
@Suppress("UNUSED_PARAMETER")
public fun VideoConfiguration(
    quality: VideoQuality = VideoQuality.FHD,
    enableAudio: Boolean = false,
    maxDuration: Duration? = null,
    outputDirectory: String? = null,
    filePrefix: String = "VID",
    maxFileSizeBytes: Long? = null,
    maxDurationMs: Long = 0L,
): VideoConfiguration = throw UnsupportedOperationException("Use VideoConfiguration { … }")

/**
 * The quality a recording of this configuration records on a camera that records [supported]: its
 * own when the camera records it; for a quality left at its default, the nearest the camera records,
 * the next lower one first; else null, which the engines return as `Unsupported(VIDEO_QUALITY)`.
 */
internal fun VideoConfiguration.qualityToRecord(supported: Set<VideoQuality>): VideoQuality? = when {
    quality in supported -> quality
    qualityChosen -> null
    else -> supported.filter { it < quality }.maxOrNull() ?: supported.filter { it > quality }.minOrNull()
}

/** The one source of the video configuration's defaults. */
internal object VideoDefaults {
    val QUALITY = VideoQuality.FHD

    /** The microphone is opt-in. */
    const val ENABLE_AUDIO = false
    val MAX_DURATION: Duration? = null
    val OUTPUT_DIRECTORY: String? = null
    const val FILE_PREFIX = "VID"
    val MAX_FILE_SIZE_BYTES: Long? = null
}
