package dev.robotcode.robotcode4ij.testing

import kotlinx.serialization.Serializable
import kotlinx.serialization.Transient
import kotlinx.serialization.json.Json
import java.net.URI

private object UriCache {
    const val MAX_SIZE = 512
    
    private val cache = object : LinkedHashMap<String, URI>(MAX_SIZE, 0.75f, true) {
        override fun removeEldestEntry(eldest: MutableMap.MutableEntry<String, URI>?): Boolean {
            return size >= MAX_SIZE
        }
    }
    
    fun get(uri: String): URI {
        return cache.getOrPut(uri) { URI.create(uri) }
    }
}

@Serializable
data class Position(val line: UInt, val character: UInt)

@Serializable data class Range(val start: Position, val end: Position)

@Serializable data class RobotCodeTestItem(
    val type: String,
    val id: String,
    val name: String,
    val longname: String,
    val lineno: Int? = null,
    val description: String? = null,
    val uri: String? = null,
    val relSource: String? = null,
    val source: String? = null,
    val children: Array<RobotCodeTestItem>? = null,
    val range: Range? = null,
    val error: String? = null,
    val tags: Array<String>? = null,
    val rpa: Boolean? = null,
    val metadata: Map<String, String>? = null
) {
    override fun equals(other: Any?): Boolean {
        if (this === other) return true
        if (javaClass != other?.javaClass) return false
        
        other as RobotCodeTestItem

        if (type != other.type) return false
        if (id != other.id) return false
        if (name != other.name) return false
        if (longname != other.longname) return false
        if (description != other.description) return false
        if (uri != other.uri) return false
        if (relSource != other.relSource) return false
        if (children != null) {
            if (other.children == null) return false
            if (!children.contentEquals(other.children)) return false
        } else if (other.children != null) return false
        if (range != other.range) return false
        if (error != other.error) return false
        if (tags != null) {
            if (other.tags == null) return false
            if (!tags.contentEquals(other.tags)) return false
        } else if (other.tags != null) return false
        if (metadata != other.metadata) return false
        
        return true
    }
    
    override fun hashCode(): Int {
        var result = type.hashCode()
        result = 31 * result + id.hashCode()
        result = 31 * result + name.hashCode()
        result = 31 * result + longname.hashCode()
        result = 31 * result + description.hashCode()
        result = 31 * result + (uri?.hashCode() ?: 0)
        result = 31 * result + (relSource?.hashCode() ?: 0)
        result = 31 * result + (children?.contentHashCode() ?: 0)
        result = 31 * result + (range?.hashCode() ?: 0)
        result = 31 * result + (error?.hashCode() ?: 0)
        result = 31 * result + (tags?.contentHashCode() ?: 0)
        result = 31 * result + (metadata?.hashCode() ?: 0)
        return result
    }
    
    @Transient
    val realUri: URI? = if (uri != null) UriCache.get(uri) else null
    
    fun isSameUri(uri: String?): Boolean {
        if (realUri == null || uri == null)
            return false
        
        val otherUri = UriCache.get(uri)
        
        return otherUri.scheme == realUri.scheme && otherUri.path == realUri.path
    }
}

/** A problem that discovery reports for a file, for example that Robot Framework cannot build a suite from it. */
@Serializable data class DiscoverDiagnostic(val range: Range? = null, val message: String, val severity: Int? = null)

@Serializable data class RobotCodeDiscoverResult(
    val items: Array<RobotCodeTestItem>? = null,
    // the problems of each file, by the file's URI
    val diagnostics: Map<String, List<DiscoverDiagnostic>>? = null,
    // True when the project's Robot Framework version supports `--parseinclude` (RF >= 6.1).
    val supportsParseInclude: Boolean? = null
) {
    override fun equals(other: Any?): Boolean {
        if (this === other) return true
        if (javaClass != other?.javaClass) return false

        other as RobotCodeDiscoverResult

        if (items != null) {
            if (other.items == null) return false
            if (!items.contentEquals(other.items)) return false
        } else if (other.items != null) return false
        if (diagnostics != other.diagnostics) return false
        if (supportsParseInclude != other.supportsParseInclude) return false

        return true
    }

    override fun hashCode(): Int {
        var result = items?.contentHashCode() ?: 0
        result = 31 * result + (diagnostics?.hashCode() ?: 0)
        result = 31 * result + (supportsParseInclude?.hashCode() ?: 0)
        return result
    }
}

// output fields that the plugin does not know are ignored
private val discoverJson = Json { ignoreUnknownKeys = true }

internal fun decodeDiscoverResult(text: String): RobotCodeDiscoverResult = discoverJson.decodeFromString(text)

/**
 * The result with the `source` of every item mapped by [toIde], as the IDE shows the file; a source that [toIde] does
 * not map stays as it is.
 */
internal fun RobotCodeDiscoverResult.withSources(toIde: (String) -> String?): RobotCodeDiscoverResult {
    fun mapped(item: RobotCodeTestItem): RobotCodeTestItem = item.copy(
        source = item.source?.let { toIde(it) ?: it },
        children = item.children?.map(::mapped)?.toTypedArray()
    )
    return copy(items = items?.map(::mapped)?.toTypedArray())
}
