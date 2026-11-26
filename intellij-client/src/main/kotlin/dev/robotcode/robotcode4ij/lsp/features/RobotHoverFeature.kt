package dev.robotcode.robotcode4ij.lsp.features

import com.intellij.psi.PsiFile
import com.redhat.devtools.lsp4ij.client.features.LSPHoverFeature
import org.eclipse.lsp4j.MarkupContent

// the header of a table whose cells are all empty; the language server writes one above the arguments of a keyword and
// above the version and scope of a library or resource file, because a Markdown table needs a header
private val EMPTY_TABLE_HEADER = Regex("""<thead>\s*<tr>(?:\s*<th[^>]*>\s*</th>)*\s*</tr>\s*</thead>\s*""")

/**
 * Adjusts the HTML that LSP4IJ converts from the language server's Markdown hover.
 *
 * It removes the header of a table when all of its cells are empty. The documentation shows such a header as a large
 * gap between a heading such as "Arguments:" and the table.
 */
@Suppress("UnstableApiUsage") class RobotHoverFeature : LSPHoverFeature() {
    override fun convertMarkDownToHtml(content: MarkupContent, file: PsiFile): String? =
        super.convertMarkDownToHtml(content, file)?.replace(EMPTY_TABLE_HEADER, "")
}
