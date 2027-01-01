"""Offline company marks for the directory and request tables."""

import base64
import json
from functools import lru_cache
from urllib.parse import urlsplit

from PySide6.QtCore import QRect, QSize, Qt
from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import QStyledItemDelegate, QStyleOptionViewItem

from .colours import INITIAL_INK, INITIAL_PAPER, LOGO_PAPER
from .system import ICON

# Only these known service subdomains can share the parent company's mark.
# Never infer the company from email, a shared form provider or a name match.
ALIASES = {
    'consumerprivacy.experian.com': 'experian.com',
    'myprivacy.equifax.com': 'equifax.com',
    'risk.lexisnexis.com': 'lexisnexis.com',
}


def company_host(website: str) -> str:
    """Match exact hostnames even when registries omit the URL scheme."""
    raw = (website or '').strip()
    if not raw or any(c.isspace() or c in ',;\\' for c in raw):
        return ''
    try:
        url = urlsplit(raw if '://' in raw else 'https://' + raw)
        if url.scheme not in ('https', 'http') or url.username is not None or url.port is not None:
            return ''
        host = (url.hostname or '').removeprefix('www.').rstrip('.')
    except ValueError:
        return ''
    return ALIASES.get(host, host)


@lru_cache(maxsize=1)
def pack() -> dict[str, str]:
    """Read the optional bundled pack once. Missing art never blocks access."""
    try:
        icons = json.loads((ICON / 'brokers.json').read_text('ascii'))
        return icons if isinstance(icons, dict) else {}
    except (OSError, ValueError):
        return {}


@lru_cache(maxsize=384)
def badge(host: str, initial: str) -> QIcon:
    """Render at high resolution on a neutral backing for either theme."""
    mark = QPixmap()
    data = pack().get(host)
    if isinstance(data, str) and len(data) < 131072:
        try:
            mark.loadFromData(base64.b64decode(data, validate=True))
        except ValueError:
            pass
    # Reserve a trailing gap, independent of the platform table style.
    square = QRect(0, 0, 72, 72)
    pix = QPixmap(90, 72)
    pix.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pix)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(LOGO_PAPER if not mark.isNull() else INITIAL_PAPER))
    painter.drawRoundedRect(square, 16, 16)
    if mark.isNull():
        font = QFont()
        font.setPixelSize(42)
        font.setBold(True)
        painter.setFont(font)
        painter.setPen(QColor(INITIAL_INK))
        painter.drawText(square, Qt.AlignmentFlag.AlignCenter, initial)
    else:
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        painter.drawPixmap(QRect(8, 8, 56, 56), mark)
    painter.end()
    return QIcon(pix)


class CompanyColumn(QStyledItemDelegate):
    """Decorate visible names without modifying text, sorting or accessible labels."""

    def __init__(self, grid, websites):
        """Keep table keys local to this page. Requests use a reference as their key."""
        super().__init__(grid)
        self.websites = websites

    def initStyleOption(self, option, index):
        """Look up the current row after sorting. Never contact a broker here."""
        super().initStyleOption(option, index)
        if index.column() != 0:
            return
        key = index.data(Qt.ItemDataRole.UserRole)
        host = company_host(self.websites.get(key, ''))
        initial = (option.text.strip()[:1].upper() or '?')[:1]
        option.icon = badge(host if host in pack() else '', initial)
        side = max(22, option.fontMetrics.height())
        option.decorationSize = QSize(round(side * 1.25), side)
        option.features |= QStyleOptionViewItem.ViewItemFeature.HasDecoration
