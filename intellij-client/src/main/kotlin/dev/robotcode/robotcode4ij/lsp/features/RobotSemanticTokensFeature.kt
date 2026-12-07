package dev.robotcode.robotcode4ij.lsp.features

import com.intellij.psi.PsiElement
import com.intellij.psi.util.elementType
import com.redhat.devtools.lsp4ij.client.features.LSPSemanticTokensFeature
import com.redhat.devtools.lsp4ij.features.semanticTokens.LSPSemanticTokenType
import dev.robotcode.robotcode4ij.psi.IRobotFrameworkElementType
import org.eclipse.lsp4j.SemanticTokenTypes

@Suppress("UnstableApiUsage") class RobotSemanticTokensFeature : LSPSemanticTokensFeature() {

    override fun isEligibleForSemanticHighlighting(element: PsiElement): Boolean {
        return element.elementType is IRobotFrameworkElementType
    }

    // Keywords behave as functions: a call is a reference, which Ctrl+hover underlines and Ctrl+click resolves at its
    // own place, and the name in a keyword's definition, which the server sends with the `declaration` modifier, is a
    // declaration. Their colors stay RobotCode's, which LSP4IJ asks for by their own names first.
    override fun getCustomSemanticTokenTypes(): List<LSPSemanticTokenType> {
        return listOf("keywordCall", "keywordCallInner", "keywordName")
            .map { LSPSemanticTokenType(it, SemanticTokenTypes.Function) }
    }
}
