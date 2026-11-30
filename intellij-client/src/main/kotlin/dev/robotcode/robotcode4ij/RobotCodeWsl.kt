package dev.robotcode.robotcode4ij

import com.intellij.execution.CantRunException
import com.intellij.execution.configurations.GeneralCommandLine
import com.intellij.execution.process.ProcessOutput
import com.intellij.execution.target.TargetBasedSdkAdditionalData
import com.intellij.execution.wsl.WSLCommandLineOptions
import com.intellij.execution.wsl.WSLDistribution
import com.intellij.execution.wsl.WslPath
import com.intellij.execution.wsl.target.WslTargetEnvironmentConfiguration
import com.intellij.openapi.application.PathManager
import com.intellij.openapi.module.Module
import com.intellij.openapi.project.Project
import com.intellij.openapi.projectRoots.Sdk
import com.intellij.openapi.util.SystemInfo
import com.intellij.remote.RemoteSdkPropertiesPaths
import com.jetbrains.python.sdk.PythonSdkUtil
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.Json
import java.io.File
import java.nio.file.Files
import java.nio.file.Path
import java.nio.file.StandardCopyOption
import java.util.zip.ZipEntry
import java.util.zip.ZipOutputStream

/**
 * Maps the paths of the IDE to the paths inside the WSL distribution [distributionId] and back, for the files inside
 * the distribution, shown with [uncPrefix] (`\\wsl.localhost\` or `\\wsl$\`), and for the files on the Windows drives
 * [driveLetters], which the distribution mounts below [mountRoot]. The longest root wins; the IDE's roots are compared
 * without case.
 */
internal class WslPathMapper(
    distributionId: String, uncPrefix: String, mountRoot: String, driveLetters: Collection<Char>
) {
    private class Root(val idePrefix: String, val wslPrefix: String, val clientUri: String)

    private val roots: List<Root>

    init {
        val mount = mountRoot.trimEnd('/') + "/"
        val host = uncPrefix.trim('\\', '/')
        roots = buildList {
            add(Root("\\\\$host\\$distributionId\\", "/", "file://$host/$distributionId/"))
            driveLetters.map { it.uppercaseChar() }.distinct().sorted().forEach { drive ->
                add(Root("$drive:\\", "$mount${drive.lowercaseChar()}/", "file:///$drive:/"))
            }
        }
    }

    /** The path inside the distribution of [idePath], or null when the distribution cannot reach it. */
    fun toWsl(idePath: String): String? {
        val path = idePath.replace('/', '\\')
        val root = roots.filter { (path + "\\").startsWith(it.idePrefix, ignoreCase = true) }
            .maxByOrNull { it.idePrefix.length } ?: return null
        return root.wslPrefix + path.drop(root.idePrefix.length).replace('\\', '/')
    }

    /** The path in the IDE of [wslPath], a path inside the distribution, or null when the IDE shows it nowhere. */
    fun toIde(wslPath: String): String? {
        val root = roots.filter { ("$wslPath/").startsWith(it.wslPrefix) }.maxByOrNull { it.wslPrefix.length }
            ?: return null
        return root.idePrefix + wslPath.drop(root.wslPrefix.length).replace('/', '\\')
    }

    /**
     * The UNC path of [idePath] inside the distribution, for example `\\wsl.localhost\Ubuntu\mnt\c\work\p` for
     * `C:\work\p`, or null when the distribution cannot reach it.
     */
    fun toUnc(idePath: String): String? {
        return toWsl(idePath)?.let { roots.first().idePrefix + it.removePrefix("/").replace('/', '\\') }
    }

    /** The values of the server's `--path-mapping` options, the IDE's URI root and the distribution's path root. */
    val pathMappingOptions: List<String> get() = roots.map { "${it.clientUri}=${it.wslPrefix}" }

    /**
     * The roots as pairs of the IDE's root, for example `\\wsl.localhost\Ubuntu\` or `C:\`, and the distribution's
     * root, `/` or `/mnt/c/`, the longest root of the distribution first, for debuggers that take the first pair that
     * contains a path.
     */
    val rootPairs: List<Pair<String, String>>
        get() = roots.sortedByDescending { it.wslPrefix.length }.map { it.idePrefix to it.wslPrefix }

    companion object {
        /**
         * The mapper for the folder [ideFolder] of a module: the files inside the distribution keep the prefix the
         * folder uses, or [defaultPrefix] for a folder on a drive.
         */
        fun forFolder(
            ideFolder: String,
            distributionId: String,
            defaultPrefix: String,
            mountRoot: String,
            driveLetters: Collection<Char>
        ): WslPathMapper {
            val prefix = WslPath.parseWindowsUncPath(ideFolder)?.let { it.wslRoot.removeSuffix(it.distributionId) }
                ?: defaultPrefix
            return WslPathMapper(distributionId, prefix, mountRoot, driveLetters)
        }
    }
}

/** The letters of the Windows drives that exist, none on other operating systems. */
internal fun existingDriveLetters(): List<Char> {
    return File.listRoots().mapNotNull { root ->
        root.path.takeIf { it.length >= 2 && it[1] == ':' && it[0].isLetter() }?.get(0)?.uppercaseChar()
    }
}

/**
 * The mapper of the files of a module with the WSL interpreter [wsl] whose folder is [folder], with the
 * distribution's [mountRoot]. A folder on a drive gets the platform's own prefix for WSL paths.
 */
internal fun wslPathMapperOf(folder: String, wsl: WslInterpreter, mountRoot: String): WslPathMapper {
    return WslPathMapper.forFolder(folder, wsl.distribution.msId, defaultWslPrefix(), mountRoot, existingDriveLetters())
}

/** The platform's own prefix of the paths inside a WSL distribution. */
internal fun defaultWslPrefix(): String = if (SystemInfo.isWin11OrNewer) "\\\\wsl.localhost\\" else "\\\\wsl$\\"

/**
 * The mapper of a run inside the distribution [distributionId] in the [workingDirectory], an IDE path, with the
 * distribution's [mountRoot]. It throws [CantRunException] with the run configuration's text when the distribution
 * cannot reach the working directory.
 */
internal fun wslRunPathMapper(
    workingDirectory: String,
    distributionId: String,
    mountRoot: String,
    defaultPrefix: String = defaultWslPrefix(),
    driveLetters: Collection<Char> = existingDriveLetters()
): WslPathMapper {
    val mapper = WslPathMapper.forFolder(workingDirectory, distributionId, defaultPrefix, mountRoot, driveLetters)
    if (mapper.toWsl(workingDirectory) == null) {
        val result = EnvironmentResult.WslFolderNotReachable(distributionId)
        throw CantRunException(result.messageFor(InterpreterOwner.RunConfiguration))
    }
    return mapper
}

/**
 * The mapper of the files of [module] when its interpreter is a WSL interpreter, with the mount root that the check of
 * the interpreter found, and null otherwise.
 */
internal fun Project.wslPathMapperOf(module: Module): WslPathMapper? {
    val environment = robotCodeEnvironment
    val interpreter = environment.interpreterOf(module)
    if (interpreter.kind != InterpreterKind.WSL) {
        return null
    }
    val wsl = wslInterpreterOf(PythonSdkUtil.findPythonSdk(module)) ?: return null
    val mountRoot = environment.wslSetupOf(interpreter)?.mountRoot ?: WSLDistribution.DEFAULT_WSL_MNT_ROOT
    return wslPathMapperOf(moduleFolder(module) ?: "", wsl, mountRoot)
}

/** The folder inside a distribution, below the user's home, that holds the copies of the bundled folder per version. */
internal const val WSL_BUNDLED_ROOT = "~/.cache/robotcode/intellij"

/**
 * Deploys the bundled folder into a distribution, once per plugin version: from the zip file `sys.argv[1]`, below the
 * folder `sys.argv[2]` for the version `sys.argv[3]`. A `bundled` folder whose marker `bundled.deployed` exists stays
 * as it is; otherwise it extracts the zip file into a temporary folder, renames that, and only then writes the marker.
 * It removes the folders of other versions and prints one JSON line with the copy's path. It avoids newer syntax, as
 * the probe does.
 */
internal val DEPLOY_SNIPPET = """
    import json, os, shutil, sys, zipfile
    archive, root, version = sys.argv[1], os.path.expanduser(sys.argv[2]), sys.argv[3]
    folder = os.path.join(root, version)
    target = os.path.join(folder, "bundled")
    marker = target + ".deployed"
    if not (os.path.isdir(target) and os.path.isfile(marker)):
        shutil.rmtree(folder, ignore_errors=True)
        temporary = os.path.join(folder, "bundled.partial")
        with zipfile.ZipFile(archive) as z:
            z.extractall(temporary)
        os.rename(temporary, target)
        open(marker, "w").close()
    for name in os.listdir(root):
        path = os.path.join(root, name)
        if name != version:
            if os.path.isdir(path) and not os.path.islink(path):
                shutil.rmtree(path, ignore_errors=True)
            else:
                os.remove(path)
    sys.stdout.write(json.dumps({"bundled": target}) + "\n")
""".trimIndent()

@Serializable
private data class DeployOutput(val bundled: String)

private val deployJson = Json { ignoreUnknownKeys = true }

/** The copy's path that the deployment snippet printed, or null when it did not run to the end. */
internal fun deployedPath(output: ProcessOutput): String? {
    if (output.isTimeout || output.exitCode != 0) {
        return null
    }
    val line = output.stdout.lines().lastOrNull { it.isNotBlank() } ?: return null
    return try {
        deployJson.decodeFromString<DeployOutput>(line).bundled
    } catch (_: IllegalArgumentException) {
        null
    }
}

/** Packs the files below [folder] into the zip file [zip], through a temporary file that it renames when complete. */
internal fun packFolder(folder: Path, zip: Path) {
    Files.createDirectories(zip.parent)
    val temporary = Files.createTempFile(zip.parent, zip.fileName.toString(), ".tmp")
    try {
        ZipOutputStream(Files.newOutputStream(temporary)).use { out ->
            Files.walk(folder).use { paths ->
                paths.filter { Files.isRegularFile(it) }.sorted().forEach { file ->
                    out.putNextEntry(ZipEntry(folder.relativize(file).joinToString("/")))
                    Files.copy(file, out)
                    out.closeEntry()
                }
            }
        }
        Files.move(temporary, zip, StandardCopyOption.REPLACE_EXISTING, StandardCopyOption.ATOMIC_MOVE)
    } finally {
        Files.deleteIfExists(temporary)
    }
}

private val packLock = Any()

/**
 * The zip file of the bundled folder for this plugin version, below the IDE's system directory; it is packed when it
 * is missing, and the zip files of other versions are removed then.
 */
internal fun bundledZip(): Path = synchronized(packLock) {
    val folder = PathManager.getSystemDir().resolve("robotcode")
    val zip = folder.resolve("bundled-${RobotCodeHelpers.versionFolder}.zip")
    if (!Files.isRegularFile(zip)) {
        packFolder(RobotCodeHelpers.bundledPath, zip)
        Files.newDirectoryStream(folder, "bundled-*.zip").use { others ->
            others.filter { it != zip }.forEach { Files.deleteIfExists(it) }
        }
    }
    zip
}

/**
 * The robotcode arguments of a process inside a WSL distribution: the bundled robotcode at [toolPath], a path inside
 * the distribution, the server's `--path-mapping` options and then the [robotCodeArguments].
 */
internal fun wslRobotCodeArguments(
    toolPath: String, pathMappingOptions: List<String>, robotCodeArguments: List<String>
): List<String> {
    return buildList {
        addAll(listOf("-u", "-X", "utf8", toolPath))
        pathMappingOptions.forEach { addAll(listOf("--path-mapping", it)) }
        addAll(robotCodeArguments)
    }
}

/**
 * The command line that runs [command] inside [distribution], in [workDirectory], an IDE path, when given. It runs
 * without a shell, whose startup files could print into the output, and without the IDE's environment, which the IDE's
 * WSL agent would pass on as it is.
 */
internal fun wslCommandLine(
    distribution: WSLDistribution, command: List<String>, workDirectory: String?, project: Project?
): GeneralCommandLine {
    val commandLine = GeneralCommandLine(command)
        .withParentEnvironmentType(GeneralCommandLine.ParentEnvironmentType.NONE)
        .withCharset(Charsets.UTF_8)
    workDirectory?.let { commandLine.withWorkDirectory(it) }
    val options = WSLCommandLineOptions().setExecuteCommandInShell(false)
    return distribution.patchCommandLine(commandLine, project, options)
}

/**
 * The distribution of a WSL interpreter and the interpreter's path inside it. PyCharm starts an interpreter added "On
 * WSL" [throughTarget], its WSL target, and a WSL Python added as a local interpreter as a local process.
 */
internal data class WslInterpreter(
    val distribution: WSLDistribution, val interpreterPath: String, val throughTarget: Boolean
)

/**
 * The WSL distribution and the interpreter path of [sdk], or null when it is no WSL interpreter: an interpreter added
 * "On WSL", whose target is a WSL distribution, or a WSL Python added as a local interpreter, an SDK without a target
 * whose home path lies inside a distribution.
 */
internal fun wslInterpreterOf(sdk: Sdk?): WslInterpreter? {
    val data = sdk?.sdkAdditionalData
    if (data is TargetBasedSdkAdditionalData) {
        val distribution = (data.targetEnvironmentConfiguration as? WslTargetEnvironmentConfiguration)?.distribution
        val interpreterPath = (data as? RemoteSdkPropertiesPaths)?.interpreterPath
        if (distribution == null || interpreterPath == null) {
            return null
        }
        return WslInterpreter(distribution, interpreterPath, throughTarget = true)
    }
    val path = sdk?.homePath?.let { WslPath.parseWindowsUncPath(it) } ?: return null
    return WslInterpreter(path.distribution, path.linuxPath, throughTarget = false)
}
