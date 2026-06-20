"""
Bullink Campaign Bot - Output Formatter
========================================
Pretty-print utilities with Unicode box-drawing frames.
Used to present CLI output in a clean, readable format.
"""

import json
import shutil
from typing import Any, Optional, List, Dict, Tuple


# ── Box-drawing characters ────────────────────────────────────────
class BoxChars:
    """Unicode box-drawing character set."""
    tl = "┌"   # top-left
    tr = "┐"   # top-right
    bl = "└"   # bottom-left
    br = "┘"   # bottom-right
    h  = "─"   # horizontal
    v  = "│"   # vertical
    lt = "├"   # left-tee
    rt = "┤"   # right-tee
    tt = "┬"   # top-tee
    bt = "┴"   # bottom-tee
    c  = "┼"   # cross


class CompactChars:
    """Compact box-drawing character set."""
    tl = "╭"
    tr = "╮"
    bl = "╰"
    br = "╯"
    h  = "─"
    v  = "│"
    lt = "├"
    rt = "┤"
    tt = "┬"
    bt = "┴"
    c  = "┼"


# ── ANSI colours ──────────────────────────────────────────────────
class Colors:
    """Terminal ANSI colour codes."""
    RESET   = "\033[0m"
    BOLD    = "\033[1m"
    DIM     = "\033[2m"
    RED     = "\033[91m"
    GREEN   = "\033[92m"
    YELLOW  = "\033[93m"
    BLUE    = "\033[94m"
    MAGENTA = "\033[95m"
    CYAN    = "\033[96m"
    WHITE   = "\033[97m"


class NoColors:
    """No-op colour fallback."""
    RESET = BOLD = DIM = RED = GREEN = YELLOW = BLUE = MAGENTA = CYAN = WHITE = ""


def _colors():
    """Return active colour palette (auto-detect support)."""
    return Colors


# ── Helpers ───────────────────────────────────────────────────────
def _term_width(fallback: int = 70) -> int:
    """Detect terminal width; return fallback if unavailable."""
    try:
        cols, _ = shutil.get_terminal_size()
        return max(cols, 40)
    except Exception:
        return fallback


def _fit(text: str, width: int, align: str = "left", pad: str = " ") -> str:
    """Fit *text* inside *width* characters, aligned."""
    text = text or ""
    if len(text) > width:
        return text[: width - 3] + "..."
    if align == "center":
        return text.center(width, pad)
    if align == "right":
        return text.rjust(width, pad)
    return text.ljust(width, pad)


def _fmt_key_value(key: str, value: Any, width: int) -> str:
    """Format a key-value pair for framed display."""
    val = str(value) if value is not None else "N/A"
    # If value is long, wrap or truncate
    kw = max(1, width // 3)
    key_str = f"  {key}:"
    sep = " " * max(1, width - len(key_str) - len(val) - 2)
    return f"{key_str}{sep}{val}"


# ── Core box printer ──────────────────────────────────────────────
def box(
    lines: List[str],
    title: Optional[str] = None,
    width: Optional[int] = None,
    compact: bool = False,
    color: Optional[str] = None,
) -> str:
    """
    Return a Unicode-framed text block.

    Parameters
    ----------
    lines:   content lines (no surrounding pipes)
    title:   optional title bar at the top
    width:   fixed inner width; auto if None
    compact: use rounded corners
    color:   ANSI colour code prefix for the frame
    """
    bc = CompactChars if compact else BoxChars
    C = _colors()
    frame_color = color or ""
    reset = C.RESET if color else ""

    # compute inner width
    max_content = max((len(ln) for ln in lines), default=0)
    inner = width or max(max_content, len(title) + 4 if title else 0)
    inner = max(inner, 3)

    out: List[str] = []

    # top border (+ title)
    if title:
        title_text = f" {title} "
        tlen = len(title_text)
        if tlen > inner:
            title_text = title_text[: inner - 3] + "..."
            tlen = len(title_text)
        left = (inner - tlen) // 2
        right = inner - tlen - left
        top = f"{bc.tl}{bc.h * left}{title_text}{bc.h * right}{bc.tr}"
    else:
        top = f"{bc.tl}{bc.h * inner}{bc.tr}"
    out.append(frame_color + top + reset)

    # content
    for ln in lines:
        safe = _fit(ln, inner)
        out.append(frame_color + f"{bc.v}{safe}{bc.v}" + reset)

    # bottom border
    out.append(frame_color + f"{bc.bl}{bc.h * inner}{bc.br}" + reset)
    return "\n".join(out)


# ── Public convenience functions ──────────────────────────────────
def print_box(
    lines: List[str],
    title: Optional[str] = None,
    width: Optional[int] = None,
    compact: bool = False,
    color: Optional[str] = None,
):
    """Print a framed text block to stdout."""
    print(box(lines, title=title, width=width, compact=compact, color=color))


def json_box(
    data: Any,
    title: Optional[str] = "Result",
    width: Optional[int] = None,
) -> str:
    """Pretty-print JSON inside a frame."""
    C = _colors()
    json_text = json.dumps(data, indent=2, ensure_ascii=False, default=str)
    lines = json_text.splitlines()
    return box(lines, title=title, width=width, color=C.CYAN)


def print_json_box(data: Any, title: Optional[str] = "Result", width: Optional[int] = None):
    """Print framed JSON directly."""
    print(json_box(data, title=title, width=width))


def table_box(
    headers: List[str],
    rows: List[List[str]],
    title: Optional[str] = None,
    width: Optional[int] = None,
    compact: bool = False,
) -> str:
    """
    Render a framed table.

    Notes
    -----
    * Column widths are computed automatically.
    * If width is not given, the table expands to fit content
      (up to terminal width).
    """
    C = _colors()
    bc = CompactChars if compact else BoxChars

    # compute per-column widths
    col_count = len(headers)
    col_widths = [len(h) for h in headers]
    for row in rows:
        for i, cell in enumerate(row[:col_count]):
            col_widths[i] = max(col_widths[i], len(str(cell)))
        # pad extra columns
        for i in range(col_count, len(row)):
            col_widths.append(len(str(row[i])))
            col_count += 1

    # total inner width = sum(col_widths) + 3 * (col_count - 1) + 2
    table_inner = sum(col_widths) + 3 * max(col_count - 1, 0)
    inner = width or table_inner
    inner = max(inner, table_inner, len(title) + 4 if title else 0)

    out: List[str] = []
    frame_color = C.BLUE
    reset = C.RESET

    # top
    if title:
        title_text = f" {title} "
        tlen = len(title_text)
        if tlen > inner:
            title_text = title_text[: inner - 3] + "..."
            tlen = len(title_text)
        left = (inner - tlen) // 2
        right = inner - tlen - left
        top = f"{bc.tl}{bc.h * left}{title_text}{bc.h * right}{bc.tr}"
    else:
        top = f"{bc.tl}{bc.h * inner}{bc.tr}"
    out.append(frame_color + top + reset)

    # header row
    header_cells = [str(h).ljust(col_widths[i]) for i, h in enumerate(headers)]
    header_line = " │ ".join(header_cells)
    header_line_padded = header_line.ljust(inner)
    out.append(frame_color + f"{bc.v}{header_line_padded}{bc.v}" + reset)

    # separator
    sep_parts = [bc.h * (col_widths[i] + 2) for i in range(col_count)]
    sep = "┼".join(sep_parts)
    # trim/adjust separator to inner width
    sep = sep[:inner]
    if len(sep) < inner:
        sep += bc.h * (inner - len(sep))
    out.append(frame_color + f"{bc.lt}{sep}{bc.rt}" + reset)

    # rows
    for row in rows:
        cells = [str(row[i] if i < len(row) else "").ljust(col_widths[i]) for i in range(col_count)]
        line = " │ ".join(cells)
        line = line.ljust(inner)
        out.append(frame_color + f"{bc.v}{line}{bc.v}" + reset)

    # bottom
    out.append(frame_color + f"{bc.bl}{bc.h * inner}{bc.br}" + reset)
    return "\n".join(out)


def print_table_box(
    headers: List[str],
    rows: List[List[str]],
    title: Optional[str] = None,
    width: Optional[int] = None,
    compact: bool = False,
):
    """Print a framed table directly."""
    print(table_box(headers, rows, title=title, width=width, compact=compact))


def info(text: str, title: Optional[str] = "INFO"):
    """Print an info-styled framed message."""
    C = _colors()
    print_box([text], title=title, color=C.BLUE)


def success(text: str, title: Optional[str] = "SUCCESS"):
    """Print a success-styled framed message."""
    C = _colors()
    print_box([text], title=title, color=C.GREEN)


def warning(text: str, title: Optional[str] = "WARNING"):
    """Print a warning-styled framed message."""
    C = _colors()
    print_box([text], title=title, color=C.YELLOW)


def error(text: str, title: Optional[str] = "ERROR"):
    """Print an error-styled framed message."""
    C = _colors()
    print_box([text], title=title, color=C.RED)


def banner(lines: List[str], width: Optional[int] = None):
    """Print a bold centered banner."""
    C = _colors()
    inner = width or max((len(ln) for ln in lines), default=0)
    boxed = box(lines, width=inner, color=C.CYAN)
    print(C.BOLD + boxed + C.RESET)


def dict_box(data: Dict[str, Any], title: Optional[str] = "Details", width: Optional[int] = None) -> str:
    """Render a dictionary as key-value pairs inside a frame."""
    C = _colors()
    lines: List[str] = []
    for k, v in data.items():
        val = str(v) if v is not None else "N/A"
        lines.append(f"{k}: {val}")
    return box(lines, title=title, width=width, color=C.MAGENTA)


def print_dict_box(data: Dict[str, Any], title: Optional[str] = "Details", width: Optional[int] = None):
    """Print framed key-value pairs directly."""
    print(dict_box(data, title=title, width=width))


# ── Legacy helpers (kept for backwards compatibility) ─────────────
def hrule(char: str = "─", width: Optional[int] = None):
    """Print a horizontal rule."""
    w = width or _term_width()
    print(char * w)


def section(title: str):
    """Print a section divider with title."""
    C = _colors()
    print(f"\n{C.BOLD}{C.CYAN}▶ {title}{C.RESET}\n")
