from dataclasses import dataclass, field
from html.parser import HTMLParser
import re
from xml.sax.saxutils import escape

ALIGNMENTS = {"left", "center", "right", "justify"}
SKIP_CONTENT_TAGS = {"script", "style", "template", "noscript", "iframe"}


@dataclass
class RichTextRun:
    text: str
    bold: bool = False
    italic: bool = False
    underline: bool = False


@dataclass
class RichTextParagraph:
    alignment: str = "left"
    runs: list[RichTextRun] = field(default_factory=list)


@dataclass
class RichTextListItem:
    alignment: str = "left"
    runs: list[RichTextRun] = field(default_factory=list)


@dataclass
class RichTextList:
    ordered: bool = False
    alignment: str = "left"
    items: list[RichTextListItem] = field(default_factory=list)


RichTextBlock = RichTextParagraph | RichTextList


def _append_run(
    runs: list[RichTextRun],
    text: str,
    *,
    bold: bool = False,
    italic: bool = False,
    underline: bool = False,
) -> None:
    if not text:
        return
    if runs and (
        runs[-1].bold == bold
        and runs[-1].italic == italic
        and runs[-1].underline == underline
    ):
        runs[-1].text += text
        return
    runs.append(RichTextRun(text=text, bold=bold, italic=italic, underline=underline))


def _alignment_from_attrs(attrs: list[tuple[str, str | None]]) -> str | None:
    for name, value in attrs:
        if name in ("data-align", "align") and value:
            normalized = value.strip().lower()
            if normalized in ALIGNMENTS:
                return normalized
    for name, value in attrs:
        if name == "style" and value:
            match = re.search(r"text-align\s*:\s*(left|center|right|justify)\b", value, re.I)
            if match:
                return match.group(1).lower()
    return None


def _style_attribute(attrs: list[tuple[str, str | None]]) -> str:
    for name, value in attrs:
        if name == "style" and value:
            return value
    return ""


class _RichTextParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.blocks: list[RichTextBlock] = []
        self.paragraph: RichTextParagraph | None = None
        self.list_block: RichTextList | None = None
        self.list_item: RichTextListItem | None = None
        self.suppressed_tags: list[str] = []
        self.depth = {"bold": 0, "italic": 0, "underline": 0}
        self.inline_stack: list[tuple[str, bool, bool, bool]] = []

    def _state(self) -> dict[str, bool]:
        return {
            "bold": self.depth["bold"] > 0,
            "italic": self.depth["italic"] > 0,
            "underline": self.depth["underline"] > 0,
        }

    def _flush_paragraph(self) -> None:
        if self.paragraph is not None:
            self.blocks.append(self.paragraph)
            self.paragraph = None

    def _flush_list_item(self) -> None:
        if self.list_block is not None and self.list_item is not None:
            self.list_block.items.append(self.list_item)
            self.list_item = None

    def _flush_list(self) -> None:
        self._flush_list_item()
        if self.list_block is not None:
            if self.list_block.items:
                self.blocks.append(self.list_block)
            self.list_block = None

    def _append_text(self, text: str, preserve: bool) -> None:
        if not text:
            return
        if self.list_block is not None:
            if not preserve and not text.strip() and self.list_item is None:
                return
            if self.list_item is None:
                self.list_item = RichTextListItem(alignment=self.list_block.alignment)
            _append_run(self.list_item.runs, text, **self._state())
            return
        if not preserve and not text.strip() and self.paragraph is None:
            return
        if self.paragraph is None:
            self.paragraph = RichTextParagraph()
        _append_run(self.paragraph.runs, text, **self._state())

    def _open_inline(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        style = _style_attribute(attrs)
        bold = tag in ("b", "strong") or bool(
            re.search(r"font-weight\s*:\s*(bold|bolder|[6-9]00)\b", style, re.I)
        )
        italic = tag in ("i", "em") or bool(
            re.search(r"font-style\s*:\s*(italic|oblique)\b", style, re.I)
        )
        underline = tag == "u" or bool(
            re.search(r"text-decoration(?:-line)?\s*:[^;]*underline", style, re.I)
        )
        if not (bold or italic or underline):
            return
        self.inline_stack.append((tag, bold, italic, underline))
        if bold:
            self.depth["bold"] += 1
        if italic:
            self.depth["italic"] += 1
        if underline:
            self.depth["underline"] += 1

    def _close_inline(self, tag: str) -> None:
        for index in range(len(self.inline_stack) - 1, -1, -1):
            stack_tag, bold, italic, underline = self.inline_stack[index]
            if stack_tag != tag:
                continue
            self.inline_stack.pop(index)
            if bold:
                self.depth["bold"] = max(0, self.depth["bold"] - 1)
            if italic:
                self.depth["italic"] = max(0, self.depth["italic"] - 1)
            if underline:
                self.depth["underline"] = max(0, self.depth["underline"] - 1)
            return

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag = tag.lower()
        if self.suppressed_tags:
            if tag in SKIP_CONTENT_TAGS:
                self.suppressed_tags.append(tag)
            return
        if tag in SKIP_CONTENT_TAGS:
            self.suppressed_tags.append(tag)
            return
        if tag == "br":
            self._append_text("\n", True)
            return
        if tag in ("ul", "ol"):
            if self.list_block is None:
                self._flush_paragraph()
                self.list_block = RichTextList(
                    ordered=tag == "ol",
                    alignment=_alignment_from_attrs(attrs) or "left",
                )
            return
        if tag == "li":
            if self.list_block is not None:
                self._flush_list_item()
                self.list_item = RichTextListItem(
                    alignment=_alignment_from_attrs(attrs) or self.list_block.alignment
                )
            return
        if tag in ("p", "div"):
            if self.list_block is not None:
                return
            self._flush_paragraph()
            self.paragraph = RichTextParagraph(
                alignment=_alignment_from_attrs(attrs) or "left"
            )
            return
        self._open_inline(tag, attrs)

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if self.suppressed_tags:
            if tag == self.suppressed_tags[-1]:
                self.suppressed_tags.pop()
            return
        if tag in ("ul", "ol"):
            self._flush_list()
            return
        if tag == "li":
            self._flush_list_item()
            return
        if tag in ("p", "div"):
            if self.list_block is None:
                self._flush_paragraph()
            return
        self._close_inline(tag)

    def handle_data(self, data: str) -> None:
        if self.suppressed_tags:
            return
        self._append_text(data, self.paragraph is not None or self.list_block is not None)

    def finish(self) -> list[RichTextBlock]:
        self.close()
        if self.list_block is not None:
            self._flush_list()
        self._flush_paragraph()
        return self.blocks


def parse_rich_text(value: str) -> list[RichTextBlock]:
    if not value:
        return []
    if not re.search(
        r"</?(?:p|div|br|b|strong|i|em|u|ul|ol|li)(?:\s[^>]*)?/?>",
        value,
        re.I,
    ):
        return [
            RichTextParagraph(
                runs=[RichTextRun(text=line)] if line else []
            )
            for line in value.splitlines() or [""]
        ]
    parser = _RichTextParser()
    parser.feed(value)
    return parser.finish()


def _run_text(runs: list[RichTextRun]) -> str:
    return "".join(run.text for run in runs)


def rich_text_to_plain_text(value: str) -> str:
    lines: list[str] = []
    for block in parse_rich_text(value):
        if isinstance(block, RichTextParagraph):
            lines.append(_run_text(block.runs))
        else:
            for index, item in enumerate(block.items, start=1):
                marker = f"{index}." if block.ordered else "-"
                text = _run_text(item.runs)
                lines.append(f"{marker} {text}" if text else marker)
    return "\n".join(lines)


def rich_text_to_reportlab_markup(runs: list[RichTextRun]) -> str:
    parts: list[str] = []
    for run in runs:
        inner = escape(run.text).replace("\r\n", "\n").replace("\n", "<br/>")
        if run.underline:
            inner = f"<u>{inner}</u>"
        if run.italic:
            inner = f"<i>{inner}</i>"
        if run.bold:
            inner = f"<b>{inner}</b>"
        parts.append(inner)
    return "".join(parts)
