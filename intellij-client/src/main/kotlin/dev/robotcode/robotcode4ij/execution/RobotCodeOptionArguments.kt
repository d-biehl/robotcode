package dev.robotcode.robotcode4ij.execution

import com.intellij.util.execution.ParametersListUtil
import dev.robotcode.robotcode4ij.testing.RobotCodeTestItem

/** Splits robot arguments like a command line, for runs without macro expansion. */
private val splitArguments: (String) -> List<String> = { ParametersListUtil.parse(it) }

/**
 * How a run passes the words of its command line: [text] passes a word as it is, [path] passes a path of the IDE as the
 * path of the same file for the run's interpreter.
 */
internal class RunWords<T>(val text: (String) -> T, val path: (String) -> T) {
    companion object {
        /** The words as they are, with each path through [path]. */
        fun plain(path: (String) -> String = { it }): RunWords<String> = RunWords({ it }, path)
    }
}

/**
 * The arguments for Robot Framework that the options of a configuration pass, in the order of VS Code's launcher:
 * languages, mode, dry run, output directory, Python path, variable files, variables, include tags and exclude tags,
 * then the robot arguments. Unset values and blank entries pass nothing. The output directory, the Python path and the
 * variable files are paths of the [words], and [parseArguments] expands and splits the robot arguments.
 */
internal fun <T> optionArguments(
    options: RobotCodeRunConfigurationOptions,
    words: RunWords<T>,
    parseArguments: (String) -> List<String> = splitArguments
): List<T> {
    fun List<String>.entries() = map { it.trim() }.filter { it.isNotEmpty() }

    return buildList {
        fun text(vararg values: String) = values.forEach { add(words.text(it)) }
        fun pathOption(name: String, path: String) {
            text(name)
            add(words.path(path))
        }

        options.languages.entries().forEach { text("--language", it) }
        when (options.mode) {
            RobotRunMode.RPA -> text("--rpa")
            RobotRunMode.NORPA -> text("--norpa")
            RobotRunMode.INHERIT -> {}
        }
        if (options.dryRun) {
            text("--dryrun")
        }
        options.outputDir?.takeIf { it.isNotBlank() }?.let { pathOption("-d", it) }
        options.pythonPath.entries().forEach { pathOption("-P", it) }
        options.variableFiles.entries().forEach { pathOption("-V", it) }
        options.variables.filterKeys { it.isNotBlank() }.forEach { (name, value) -> text("-v", "$name:$value") }
        options.includeTags.entries().forEach { text("-i", it) }
        options.excludeTags.entries().forEach { text("-e", it) }
        options.robotArguments?.takeIf { it.isNotBlank() }?.let { parseArguments(it).forEach { word -> text(word) } }
    }
}

/**
 * The arguments for Robot Framework of a run: the options of the configuration, then the arguments of its target, which
 * are the selection arguments or the paths, as [words]. The robot arguments go through [parseArguments].
 */
internal fun <T> robotFrameworkArguments(
    options: RobotCodeRunConfigurationOptions,
    model: Array<RobotCodeTestItem>,
    supportsParseInclude: Boolean,
    words: RunWords<T>,
    parseArguments: (String) -> List<String> = splitArguments
): List<T> {
    return optionArguments(options, words, parseArguments) +
        targetArguments(options, model, supportsParseInclude, words)
}
