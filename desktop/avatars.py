"""Profile pictures are local UI preferences. Only a small re-encoded copy is kept."""

from pathlib import Path

from PySide6.QtCore import QBuffer, QIODevice, QRectF, Qt
from PySide6.QtGui import (
    QImage,
    QImageReader,
    QImageWriter,
    QPainter,
    QPainterPath,
    QPixmap,
)
from PySide6.QtWidgets import QApplication, QFileDialog, QLabel, QLineEdit

from fuck_data_brokers import errors

from .widgets import ActionGrid, button, dialog, field, label, row, show_issue

SIDE = 160


def thumbnail(path: Path) -> str:
    """Decode bounded photos and discard filenames, EXIF data and unused pixels."""
    if not path.is_file() or path.stat().st_size > 10 * 1024 * 1024:
        raise errors.Oops('Choose a PNG or JPEG up to 10 MB.')
    reader = QImageReader(str(path))
    reader.setDecideFormatFromContent(True)
    size = reader.size()
    if (
        reader.format().data() not in (b'jpeg', b'png')
        or size.isEmpty()
        or size.width() * size.height() > 32_000_000
    ):
        raise errors.Oops('Choose a valid PNG or JPEG up to 32 megapixels.')
    reader.setAutoTransform(True)
    if min(size.width(), size.height()) > SIDE:
        reader.setScaledSize(size.scaled(SIDE, SIDE, Qt.AspectRatioMode.KeepAspectRatioByExpanding))
    picture = reader.read()
    if picture.isNull():
        raise errors.Oops('Unable to read this picture. Try a different PNG or JPEG.')
    # A fresh image retains no metadata from the source. Crop around the centre.
    square = QImage(SIDE, SIDE, QImage.Format.Format_ARGB32)
    square.fill(Qt.GlobalColor.transparent)
    painter = QPainter(square)
    edge = min(picture.width(), picture.height())
    source = QRectF((picture.width() - edge) / 2, (picture.height() - edge) / 2, edge, edge)
    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    painter.drawImage(QRectF(0, 0, SIDE, SIDE), picture, source)
    painter.end()
    data = QBuffer()
    if not data.open(QIODevice.OpenModeFlag.WriteOnly) or not QImageWriter(data, b'png').write(square):
        raise errors.Oops('Unable to prepare this picture.')
    return bytes(data.data().toBase64().data()).decode('ascii')


def portrait(encoded: str, *, header=False) -> QPixmap:
    """Return a round photo, or an empty pixmap so missing artwork can fall back."""
    from PySide6.QtCore import QByteArray

    if not isinstance(encoded, str) or not encoded or len(encoded) > 200_000:
        return QPixmap()
    # Check the saved image dimensions before allocating pixel storage.
    data = QByteArray.fromBase64(encoded.encode())
    if data.data()[:24] != b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR' + SIDE.to_bytes(4, 'big') * 2:
        return QPixmap()
    source = QImage.fromData(data)
    if source.isNull() or source.width() != SIDE or source.height() != SIDE:
        return QPixmap()
    result = QPixmap(round(SIDE * 4 / 3) if header else SIDE, SIDE)
    result.fill(Qt.GlobalColor.transparent)
    painter = QPainter(result)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    mask = QPainterPath()
    mask.addEllipse(QRectF(0, 0, SIDE, SIDE))
    painter.setClipPath(mask)
    painter.drawImage(0, 0, source)
    painter.end()
    return result


class ProfilePhoto(QLabel):
    """Scale the same thumbnail when zoom changes and recolour empty portraits."""

    def __init__(self, encoded: str, zoom: int):
        """Decode once for the lifetime of this card."""
        super().__init__()
        self._portrait = portrait(encoded)
        if self._portrait.isNull():
            self.setObjectName('emptyPortrait')
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.refresh(zoom)

    def refresh(self, zoom: int) -> None:
        """Match the current palette without recreating the profile list."""
        from .theme import glyph

        size = round(48 * zoom / 100)
        self.setFixedSize(size, size)
        if self._portrait.isNull():
            palette = QApplication.palette()
            colour = palette.buttonText().color().name()
            self.setPixmap(glyph('Profiles', colour).pixmap(size // 2, size // 2))
        else:
            self.setPixmap(self._portrait.scaledToWidth(size, Qt.TransformationMode.SmoothTransformation))


def edit_identity(window) -> None:
    """Keep edits provisional until Save, even after choosing or removing a picture."""
    active = window.opts['active']
    email = window.state['profile']['email']
    current = window.opts['names'][active]
    picture = window.opts.get('pictures', {}).get(active, '')
    win, box = dialog(window, 'Personalise profile')
    name = field(box, 'Profile name (optional)', QLineEdit('' if current == email else current))
    name.setPlaceholderText(email)
    box.addWidget(
        label('Leave the name blank to use your email. This does not change your letters.', 'sub', True)
    )
    photo = label('')
    photo.setAlignment(Qt.AlignmentFlag.AlignCenter)
    photo.setMinimumHeight(84)
    box.addWidget(photo)
    warning = label('', 'issue', True)
    warning.hide()

    def update(encoded):
        """Refresh the staged image without changing saved preferences."""
        nonlocal picture
        picture = encoded
        warning.hide()
        pix = portrait(encoded)
        if pix.isNull():
            photo.setText('No picture selected')
        else:
            photo.setPixmap(pix.scaledToWidth(80, Qt.TransformationMode.SmoothTransformation))
        remove.setEnabled(bool(picture))

    def choose():
        """Ask for a local image and report decode failures in the editor."""
        path, _ = QFileDialog.getOpenFileName(
            win, 'Choose profile picture', '', 'Pictures (*.png *.jpg *.jpeg)'
        )
        if path:
            try:
                update(thumbnail(Path(path)))
            except (errors.Oops, OSError) as exc:
                show_issue(warning, picker, str(exc))

    def save():
        """Leave the editor open when the profile name conflicts with another one."""
        try:
            window.manager.personalise(name.text(), email, picture)
        except (errors.Oops, OSError) as exc:
            show_issue(warning, name, str(exc))
            return
        win.accept()

    picker = button('Choose picture', choose, icon='picture')
    remove = button('Remove picture', lambda: update(''))
    box.addWidget(ActionGrid(picker, remove))
    box.addWidget(
        label(
            'A small copy stays on this device. Use a sample image in the demo.'
            if window.demo
            else 'Only a small copy is saved locally. The original file is unchanged.',
            'sub',
            True,
        )
    )
    box.addWidget(warning)
    box.addLayout(row(None, button('Cancel', win.reject), button('Save', save, True, icon='check')))
    update(picture)
    if win.exec():
        window.rebuild()
