package dev.robotcode.robotcode4ij.execution

import com.intellij.execution.target.TargetEnvironment
import com.intellij.execution.target.TargetEnvironmentRequest
import dev.robotcode.robotcode4ij.RobotCodeHelpers
import dev.robotcode.robotcode4ij.WslInterpreter
import dev.robotcode.robotcode4ij.WslPathMapper
import java.nio.file.InvalidPathException
import java.nio.file.Path
import java.util.function.Function
import kotlin.io.path.pathString

/**
 * A run inside the distribution of its WSL [interpreter]: the distribution's copy of the bundled folder at
 * [bundledPath], and the [mapper] of the run's paths, built from its working directory.
 */
internal class WslRun(val interpreter: WslInterpreter, val bundledPath: String, val mapper: WslPathMapper)

/**
 * The script of a run, as [words]: the bundled robotcode in the distribution's copy, a path inside the distribution
 * already, for a WSL run, and the bundled robotcode's path otherwise.
 */
internal fun <T> runScript(wslRun: WslRun?, words: RunWords<T>): T {
    return wslRun?.let { words.text("${it.bundledPath}/tool/robotcode") }
        ?: words.path(RobotCodeHelpers.robotCodePath.pathString)
}

/**
 * The path inside the distribution of [path], an argument of a run with a WSL Python added as a local interpreter; a
 * relative path, which is relative to the working directory, and a path that the distribution cannot reach stay as
 * they are.
 */
internal fun wslArgumentPath(mapper: WslPathMapper, path: String): String = mapper.toWsl(path) ?: path

/** A word of a command line that is the same on every target. */
internal fun constantWord(value: String): Function<TargetEnvironment, String> = Function { value }

/** [path] as an absolute path of the IDE, or null when it is relative or no path. */
internal fun absolutePathOf(path: String): Path? {
    return try {
        Path.of(path).takeIf { it.isAbsolute }
    } catch (_: InvalidPathException) {
        null
    }
}

/**
 * Makes [path] an upload root of the request unless one contains it already, as PyCharm does for the folders of the
 * project and the module, so that the target can resolve it.
 */
internal fun TargetEnvironmentRequest.ensureUploadRoot(path: Path) {
    if (uploadVolumes.none { path.startsWith(it.localRootPath) }) {
        uploadVolumes += TargetEnvironment.UploadRoot(path, TargetEnvironment.TargetPath.Temporary())
    }
}
