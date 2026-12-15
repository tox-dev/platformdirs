# ruff:ignore[implicit-namespace-package]  # config module, not a package
"""Configuration for Sphinx."""

from __future__ import annotations

import os
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING, Final

from docutils import nodes
from sphinx_design.shared import PassthroughTextElement
from sphinxcontrib.mermaid import mermaid

from platformdirs.version import __version__

if TYPE_CHECKING:
    from sphinx.application import Sphinx

author: Final[str] = "The platformdirs team"
project: Final[str] = "platformdirs"
copyright: Final[str] = "2021, The platformdirs team"  # ruff:ignore[builtin-variable-shadowing]  # Sphinx reads the variable by this name

release = __version__
version = release
extensions = [
    "sphinx_llm.txt",
    "sphinx.ext.autodoc",
    "sphinx.ext.autosectionlabel",
    "sphinx.ext.extlinks",
    "sphinx.ext.viewcode",
    "sphinx.ext.intersphinx",
    "sphinx_autodoc_typehints",
    "sphinx_copybutton",
    "sphinx_design",
    "sphinx_sitemap",
    "sphinxcontrib.mermaid",
    "sphinxcontrib.towncrier.ext",  # render unreleased news fragments as a draft "Unreleased" section
    "sphinxext.opengraph",
]
html_theme: Final[str] = "furo"
html_logo = html_favicon = "platformdirs.svg"
html_title, html_last_updated_fmt = "platformdirs", datetime.now(tz=UTC).isoformat()
pygments_style, pygments_dark_style = "sphinx", "monokai"
autoclass_content, autodoc_member_order, autodoc_typehints = "class", "bysource", "none"
autodoc_default_options = {
    "member-order": "bysource",
    "undoc-members": True,
    "show-inheritance": True,
}
default_role: Final[str] = "any"
autosectionlabel_prefix_document: Final[bool] = True
intersphinx_mapping = {"python": ("https://docs.python.org/3", None)}
extlinks = {
    "issue": ("https://github.com/tox-dev/platformdirs/issues/%s", "issue #%s"),
    "pr": ("https://github.com/tox-dev/platformdirs/issues/%s", "PR #%s"),
    "user": ("https://github.com/%s", "@%s"),
}
copybutton_prompt_text: Final[str] = r">>> |\.\.\. |\$ "
copybutton_prompt_is_regexp: Final[bool] = True
html_baseurl: Final[str] = "https://platformdirs.readthedocs.io/en/latest/"
sitemap_url_scheme: Final[str] = "{link}"
ogp_site_url: Final[str] = "https://platformdirs.readthedocs.io/en/latest/"
ogp_site_name: Final[str] = "platformdirs"
ogp_enable_meta_description: Final[bool] = True
towncrier_draft_autoversion_mode: Final[str] = "draft"
towncrier_draft_include_empty: Final[bool] = (
    True  # keep the docs build green right after a release, when no fragments remain
)
towncrier_draft_working_directory = Path(__file__).parent.parent
# Towncrier news fragments are rST snippets folded into changelog.rst at release; they are not standalone pages.
exclude_patterns = ["changelog/*"]

markdown_http_base = os.environ.get("READTHEDOCS_CANONICAL_URL", "")


def setup(app: Sphinx) -> None:
    # Give repeated release categories stable, version-scoped labels.
    app.connect("doctree-read", _label_release_categories, priority=400)
    app.connect("doctree-resolved", _render_markdown_nodes)


def _label_release_categories(app: Sphinx, document: nodes.document) -> None:
    if app.env.current_document.docname != "changelog":
        return
    for section in document.findall(nodes.section):
        if section[0].astext() not in {
            "Added",
            "Changes",
            "Fixed",
            "Documentation",
            "Breaking changes",
            "Security",
            "Performance",
            "Deprecated",
            "Removed",
            "Packaging",
        }:
            continue
        if anchor := next((identifier for identifier in section["ids"] if identifier.startswith("release-")), None):
            # Auto labels use the title source; each version needs its own category label.
            section["ids"] = [anchor]
            section[0].rawsource = anchor


def _render_markdown_nodes(app: Sphinx, tree: nodes.document, _docname: str) -> None:
    if app.builder.format != "markdown":
        return
    for diagram in tree.findall(mermaid):
        diagram.replace_self(nodes.literal_block("", diagram["code"], language="mermaid"))
    for card in tree.findall(PassthroughTextElement):
        card.replace_self(nodes.paragraph("", "", *card.children))
    for separator in tree.findall(nodes.abbreviation):
        separator.replace_self(nodes.Text(separator.astext()))
