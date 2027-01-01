"""Application-wide Qt appearance, bundled fonts and scalable icon rendering."""

from PySide6.QtCore import QDir, QRectF, Qt
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontDatabase,
    QIcon,
    QPainter,
    QPalette,
    QPixmap,
    QPixmapCache,
)
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QApplication

from .artwork import PATHS
from .colours import ICON_ROLES, LIGHT, colours
from .system import ICON, ROOT


def tone(role: str) -> str:
    """Read the active palette without retaining a reference to a window."""
    app = QApplication.instance()
    palette = app.property('fdbTones') if app else None
    return (palette or LIGHT)[role]


def symbol_colour(key: str) -> str:
    """Keep a symbol consistent across navigation and labelled actions."""
    return tone(ICON_ROLES.get(key, 'ink'))


def glyph(key, color, *, labelled=False):
    """Render a navigation or action icon in the current foreground colour."""
    # Qt owns and evicts pixmaps under its existing memory limit. Cache only
    # artwork, never buttons or pages, and keep each theme's tint independent.
    cache_key = f'fdb:glyph:{key}:{color}:{labelled}'
    cached = QPixmap()
    if QPixmapCache.find(cache_key, cached):
        return QIcon(cached)
    path = PATHS[key]
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><path d="{path}" fill="none" stroke="{color}" stroke-width="1.8" stroke-linejoin="round" stroke-linecap="round"/></svg>'
    # Fusion leaves a fixed, narrow space between icon and text. Reserve a
    # transparent trailing third for labelled icons, without padding the label
    # itself. Qt still centres the group and reports its full width to layouts.
    pix = QPixmap(96 if labelled else 72, 72)
    pix.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pix)
    QSvgRenderer(svg.encode()).render(painter, QRectF(0, 0, 72, 72))
    painter.end()
    QPixmapCache.insert(cache_key, pix)
    return QIcon(pix)


def labelled_icon_size(size: int):
    """Match the padded icon aspect ratio at any zoom or monitor scale."""
    from PySide6.QtCore import QSize

    return QSize(round(size * 4 / 3), size)


def brand(dark, tray=False):
    """Load the available icon sizes for the requested surface."""
    kind = 'Notification' if tray else 'Desktop'
    mode = 'Dark' if dark else 'Light'
    icon = QIcon()
    for file in ICON.glob(f'FDB-{kind}-{mode}-*.png'):
        icon.addFile(str(file))
    return icon


def apply_font(app: QApplication, options) -> None:
    """Register the optional reading font once and apply the current zoom."""
    family = app.property('bodyFont')
    if options.get('dyslexic'):
        # Application fonts stay local to this process. Register only once across restyles.
        if app.property('readingFont') is None:
            for face in ('Regular', 'Bold'):
                path = ROOT / 'desktop' / 'fonts' / f'OpenDyslexic-{face}.otf'
                font_id = QFontDatabase.addApplicationFont(str(path))
                if face == 'Regular':
                    families = QFontDatabase.applicationFontFamilies(font_id)
                    app.setProperty('readingFont', families[0] if families else '')
        family = app.property('readingFont') or family
    font = QFont(family)
    font.setPointSizeF(10.5 * options['zoom'] / 100 * options.get('text_size', 100) / 100)
    app.setFont(font)


def appearance(options):
    """Apply palette, font and scaling and return the active theme colours."""
    app = QApplication.instance()
    if not isinstance(app, QApplication):
        raise RuntimeError('Create QApplication before applying the desktop theme.')
    dark = options['theme'] == 'Dark' or (
        options['theme'] == 'System' and app.styleHints().colorScheme() == Qt.ColorScheme.Dark
    )
    tones = colours(dark, bool(options.get('contrast')))
    if options.get('colour_safe'):
        # Distinguish resolved records from orange drafts without relying on red/green.
        tones = dict(tones, done=tones['accent'], done_bg=tones['wash'])
    # Publish before Qt dispatches palette events to existing command buttons.
    app.setProperty('fdbTones', tones)
    bg, surface, ink, muted = (tones[k] for k in ('bg', 'card', 'ink', 'sub'))
    border, accent, wash = (tones[k] for k in ('line', 'accent', 'wash'))
    rail, outline, focus = (tones[k] for k in ('rail', 'outline', 'focus'))
    # Keep metric colours paired with their background when switching themes.
    tile_height = round(76 * options['zoom'] / 100 * options.get('text_size', 100) / 100)
    metrics = ''.join(
        f'QPushButton#{role} {{min-height:{tile_height}px;background:{tones[role + "_bg"]};border:1px solid {border};border-radius:7px}}'
        f'QPushButton#{role} QLabel {{color:{tones[role]}}}'
        f'QPushButton#{role}:hover,QPushButton#{role}:focus {{border:2px solid {focus}}}'
        for role in ('draft', 'sent', 'done')
    )
    tick = 'dark' if dark else 'light'
    arrow = 'light' if dark else 'dark'
    QDir.setSearchPaths('fdbicons', [str(ICON)])
    palette = QPalette()
    for role, value in [
        ('Window', bg),
        ('Base', surface),
        ('Text', ink),
        ('ButtonText', ink),
        ('WindowText', ink),
        ('Button', surface),
        ('Highlight', accent),
        ('HighlightedText', surface),
        ('PlaceholderText', muted),
    ]:
        palette.setColor(getattr(QPalette, role), QColor(value))
    app.setPalette(palette)
    apply_font(app, options)

    def px(n: int) -> int:
        """Scale logical pixels for user zoom and leave monitor scaling to Qt."""
        return round(n * options['zoom'] / 100)

    height = max(24, px(36 if options.get('large') else 26))
    indicator = max(18, px(23 if options.get('large') else 18))
    app.setStyleSheet(f"""
        QMainWindow, QDialog, QWidget#canvas, QScrollArea {{background:{bg}; border:0}}
        QWidget {{color:{ink}; selection-color:{surface}; selection-background-color:{accent}}}
        QFrame#panel {{background:{surface};border:1px solid {border}; border-radius:6px}}
        QWidget#rail {{background:{rail};border:0}}
        QWidget#navDivider {{background:{border};margin:6px 20px 7px}}
        QFrame#activeProfile {{background:{surface};border:1px solid {accent};border-radius:6px}}
        QLabel#emptyPortrait {{background:{bg};border-radius:{px(48) // 2}px}}
        QLabel#profileNumber {{color:{muted};font-size:{px(13)}px;font-weight:600}}
        {metrics}
        QLabel {{background:transparent;border:none}}
        QLabel#title {{font-size:{px(27)}px;font-weight:600}}
        QLabel#heading {{font-size:{px(18)}px;font-weight:600}}
        QLabel#issue {{color:{ink};font-weight:600;padding:8px;border-left:4px solid {tones['rose']};background:{tones['rose_bg']}}}
        QLabel#current {{color:{accent};background:{wash};font-weight:600;font-size:{px(13)}px;border-radius:5px;padding:4px 9px}}
        QLabel#sub {{color:{muted}}}
        QLabel#tag {{color:{muted};font-size:{px(13)}px;font-weight:600}}
        QLabel#number {{font-size:{px(27)}px;font-weight:600;color:{ink}}}
        QPushButton,QLineEdit,QComboBox,QSpinBox,QPlainTextEdit,QTableWidget,QTextBrowser {{
          border:1px solid {border};border-radius:5px;background:{surface};padding:5px 10px;min-height:{height}px}}
        QPushButton {{font-weight:600;padding:6px 14px}}
        QLineEdit,QComboBox,QSpinBox,QPlainTextEdit {{border-color:{outline}}}
        QComboBox::down-arrow {{image:url(fdbicons:down-{arrow}.svg);width:{px(16)}px;height:{px(16)}px}}
        QComboBox::drop-down {{border:none;width:{max(28, px(30))}px}}
        QWidget#commands QPushButton {{padding:6px 10px}}
        QPushButton#icon {{min-width:{height}px;padding:5px;border-color:transparent;background:transparent}}
        QPushButton#icon:hover {{background:{wash};border-color:{outline}}}
        QPushButton:checked {{background:{wash};border-color:{accent}}}
        QPushButton:hover {{background:{wash};border-color:{accent}}}
        QPushButton#nav {{text-align:left;border:0;background:transparent;padding:11px 14px 11px 20px;font-weight:400;border-radius:0}}
        QPushButton#nav:hover {{background:{wash}}}
        QPushButton#nav:checked {{color:{accent};background:{bg};font-weight:700;border-color:transparent}}
        QPushButton#primary {{background:{accent};color:{surface};border-color:{accent}}}
        QPushButton#primary:hover {{border:1px solid {ink}}}
        QPushButton:pressed {{background:{wash};border-color:{focus}}}
        QPushButton:disabled,QPushButton#primary:disabled {{color:{muted};background:{bg};border-color:{border}}}
        QTableWidget {{padding:0;gridline-color:{border}}}
        QHeaderView::section {{text-align:left;background:{bg};color:{ink};font-weight:600;border:none;border-bottom:1px solid {border};padding:10px;font-weight:600}}
        QTableWidget::item {{padding:8px 10px;border:none;border-bottom:1px solid {border}}}
        QTableWidget::item:hover {{background:{wash}}}
        QTableWidget#requestRows::item:hover:!selected {{background:transparent;border-bottom:1px solid {focus}}}
        QTableWidget::item:selected {{background:{accent};color:{surface}}}
        QCheckBox {{spacing:10px;min-height:{height}px;border:2px solid transparent;border-radius:4px;padding:2px}}
        QCheckBox::indicator {{width:{indicator}px;height:{indicator}px;border:2px solid {outline};
            background:{surface};border-radius:4px}}
        QCheckBox::indicator:hover {{border-color:{accent}}}
        QCheckBox::indicator:checked {{background:{accent};border-color:{accent};image:url(fdbicons:tick-{tick}.svg)}}
        QCheckBox:disabled {{color:{muted}}}
        QCheckBox::indicator:disabled:unchecked {{border:2px dashed {outline};background:{bg}}}
        QCheckBox::indicator:disabled:checked {{border-color:{muted};background:{muted}}}
        QPushButton:focus,QPushButton#primary:focus,QLineEdit:focus,QPlainTextEdit:focus,QComboBox:focus,QSpinBox:focus {{
            border:3px solid {focus};padding:3px 8px}}
        QPushButton:focus,QPushButton#primary:focus {{padding:4px 12px}}
        QPushButton#primary:focus {{background:{surface};color:{ink}}}
        QWidget#commands QPushButton:focus {{padding:4px 8px}}
        QPushButton#icon:focus {{border:3px solid {focus};padding:3px}}
        QPushButton#nav:focus {{border:2px solid {focus};border-right:0;padding:9px 14px 9px 18px}}
        QTableWidget:focus,QCheckBox:focus {{border:2px solid {focus}}}
        QToolTip {{color:{ink};background:{surface};border:1px solid {border};padding:5px}}
    """)
    app.setWindowIcon(brand(dark))
    return dark, ink
