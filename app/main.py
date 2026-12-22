from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtCore import QByteArray, QEvent, QRect, QSize, Qt, QTimer
from PySide6.QtGui import QAction, QColor, QGuiApplication, QIcon, QKeySequence, QPainter, QPen, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (
    QApplication,
    QAbstractItemView,
    QComboBox,
    QDialog,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QStackedWidget,
    QStyle,
    QStyledItemDelegate,
    QTableWidget,
    QTableWidgetItem,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from app.dialogs import (
    BatchEditDialog,
    DeleteConfirmationDialog,
    ExportDialog,
    GroupColorDialog,
    GroupNameDialog,
    ImportPreviewDialog,
    PasteListDialog,
    PersonDialog,
)
from app.storage import load_recipient_data, save_recipient_data
from app.theme import PRIMARY_BUTTON, SECONDARY_BUTTON, SUBTLE_BUTTON, apply_app_theme, mark_button
from app.ui_helpers import empty_state_message, workspace_title
from core.exporting import (
    COPY_DIGITS,
    COPY_DISPLAYED,
    COPY_E164,
    SCOPE_ALL,
    SCOPE_GROUP,
    SCOPE_SEARCH,
    SCOPE_SELECTION,
    backup_json,
    build_copy_text,
    export_csv,
    export_txt,
    export_xlsx_bytes,
    parse_backup_json,
    resolve_recipient_scope,
)
from core.groups import (
    ALL_RECIPIENTS,
    assign_to_group,
    batch_update_recipients,
    collect_groups,
    create_group,
    DEFAULT_GROUP,
    DEFAULT_GROUP_COLOR,
    delete_group,
    delete_group_color,
    ensure_group_colors,
    find_recipient_index_by_phone,
    filtered_recipient_indexes,
    GROUP_COLOR_PALETTE,
    suggested_group_color,
    group_name_error,
    remove_from_group,
    valid_recipient_groups,
    preferred_group,
    recipient_phone_key,
    rename_group_color,
    rename_group,
    resolve_group_color,
    SORT_GROUP,
    SORT_PHONE,
    SORT_RECENT,
    valid_group_or_default,
)
from core.importing import add_import_rows as apply_import_rows
from core.importing import preview_import_file, preview_summary, remove_imported_numbers
from core.group_tree import (
    group_display_name,
    group_display_path,
    prepare_poursend_groups,
    add_group_record,
    children_of,
    group_scope_names,
    move_group_record,
    normalize_group_tree,
    record_by_id,
    record_by_name,
    remove_group_records,
    resolved_group_color,
    serialize_group_tree,
    visible_group_records,
)
from core.phone import PHONE_FORMATS, format_phone_number, normalize_us_phone
from core.version import __version__


ALL_RECIPIENTS_LABEL = "All Recipients"
NO_CHECKED_RECIPIENTS_MESSAGE = "No recipients are checked. Select one or more recipients in the Select column, then try again."
APP_LOGO_ASSET = "assets/poursend-logo.png"
APP_ICON_ASSET = "assets/poursend-icon-256.png"
BRAND_BLUE = "#5d8ff3"
BRAND_BLUE_DARK = "#4779df"
BRAND_SELECTION = "#edf4ff"


class LayoutMetrics:
    DEFAULT_WINDOW = QSize(1440, 900)
    MIN_WINDOW = QSize(360, 300)
    HEADER_MIN_HEIGHT = 72
    HEADER_MARGIN_X = 26
    HEADER_MARGIN_Y = 10
    HEADER_MARGIN_RIGHT = 22
    CONTROL_HEIGHT = 46
    PRIMARY_CONTROL_HEIGHT = 48
    LOGO_SIZE = 68
    LOGO_MIN_SIZE = 46
    ICON_BUTTON_SIZE = 26
    ICON_SIZE = 18
    SIDEBAR_MIN_WIDTH = 168
    SIDEBAR_PREFERRED_WIDTH = 267
    SIDEBAR_MAX_WIDTH = 300
    SIDEBAR_PADDING = 8
    LIST_ITEM_SPACING = 2
    SEARCH_MIN_WIDTH = 80
    SEARCH_MAX_WIDTH = 460
    SORT_FIELD_MIN_WIDTH = 120
    SORT_DIRECTION_MIN_WIDTH = 120
    PHONE_FORMAT_MIN_WIDTH = 120
    COPY_SCOPE_MIN_WIDTH = 120
    COPY_FORMAT_MIN_WIDTH = 120
    PAGE_TITLE_MAX_WIDTH = 460
    BUTTON_MIN_WIDTHS = {
        "add": 150,
        "paste": 112,
        "more": 96,
    }
    BUTTON_MINIMUM_WIDTHS = {
        "add": 38,
        "paste": 38,
        "more": 42,
    }
    TABLE_SELECT_WIDTH = 76
    TABLE_GROUP_MIN_WIDTH = 222
    TABLE_GROUP_MAX_WIDTH = 520
    TABLE_NOTES_MIN_WIDTH = 120
    TABLE_HEADER_HEIGHT = 48
    TABLE_ROW_HEIGHT = 48
    SIDEBAR_ROW_HEIGHT = 38
    BADGE_HEIGHT = 30
    PAGE_MARGIN_X = 18
    PAGE_MARGIN_Y = 20
    PANEL_MARGIN_X = 24
    PANEL_MARGIN_Y = 20
    EMPTY_TEXT_MAX_WIDTH = 520
    SPACING_XXS = 4
    SPACING_XS = 8
    SPACING_SM = 8
    SPACING_MD = 12
    SPACING_LG = 16
    SPACING_XL = 24
    BRAND_GAP = 8


COMMAND_LABELS = {
    "add": ("Add Recipient", "Add"),
    "paste": ("Paste List", "Paste"),
    "more": ("More", "More"),
}


SVG_ICONS = {
    "add": '<path d="M12 5v14M5 12h14"/>',
    "clipboard": '<rect x="8" y="5" width="8" height="3" rx="1"/><path d="M7 7h-1a2 2 0 0 0-2 2v9a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V9a2 2 0 0 0-2-2h-1"/><path d="M8 12h8M8 16h6"/>',
    "copy": '<rect x="8" y="8" width="11" height="11" rx="2"/><path d="M5 15H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h8a2 2 0 0 1 2 2v1"/>',
    "download": '<path d="M12 3v12"/><path d="m7 10 5 5 5-5"/><path d="M5 21h14"/>',
    "edit": '<path d="M4 20h4l10.5-10.5a2.1 2.1 0 0 0-3-3L5 17v3z"/><path d="m13.5 6.5 4 4"/>',
    "file-up": '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><path d="M14 2v6h6"/><path d="M12 18v-6"/><path d="m9 15 3-3 3 3"/>',
    "expand": '<path d="m9 5 7 7-7 7" stroke-width="2.85"/>',
    "collapse": '<path d="m5 9 7 7 7-7" stroke-width="2.85"/>',
    "more": '<path d="M6 9l6 6 6-6"/>',
    "palette": '<path d="M12 3a9 9 0 1 0 0 18h1.5a1.5 1.5 0 0 0 0-3H12a2 2 0 0 1 0-4h3a6 6 0 0 0 0-12h-3z"/><circle cx="7.5" cy="10" r="1"/><circle cx="9.5" cy="6.5" r="1"/><circle cx="14" cy="6.5" r="1"/>',
    "phone": '<path d="M22 16.9v3a2 2 0 0 1-2.2 2 19.8 19.8 0 0 1-8.6-3.1 19.4 19.4 0 0 1-6-6A19.8 19.8 0 0 1 2.1 4.2 2 2 0 0 1 4.1 2h3a2 2 0 0 1 2 1.7c.1.9.3 1.8.6 2.6a2 2 0 0 1-.5 2.1L8 9.6a16 16 0 0 0 6.4 6.4l1.2-1.2a2 2 0 0 1 2.1-.5c.8.3 1.7.5 2.6.6a2 2 0 0 1 1.7 2z"/>',
    "search": '<circle cx="11" cy="11" r="7"/><path d="m16 16 5 5"/>',
    "star": '<path d="m12 3 2.8 5.7 6.2.9-4.5 4.4 1.1 6.2-5.6-3-5.6 3 1.1-6.2L3 9.6l6.2-.9z"/>',
    "tag": '<path d="M20 13 11 22 2 13V2h11l7 7z"/><circle cx="7.5" cy="7.5" r="1.5"/>',
    "trash": '<path d="M3 6h18"/><path d="M8 6V4h8v2"/><path d="M19 6l-1 14H6L5 6"/><path d="M10 11v5M14 11v5"/>',
    "user-add": '<path d="M15 21a6 6 0 0 0-12 0"/><circle cx="9" cy="7" r="4"/><path d="M19 8v6M16 11h6"/>',
    "user-minus": '<path d="M15 21a6 6 0 0 0-12 0"/><circle cx="9" cy="7" r="4"/><path d="M16 11h6"/>',
}


GROUP_ICONS = {
    "all": (
        '<g transform="rotate(-8 16 16)" fill="{ink}">'
        '<rect x="4" y="4" width="10" height="10" rx="3"/>'
        '<rect x="4" y="17" width="10" height="10" rx="3"/>'
        '<rect x="17" y="17" width="10" height="10" rx="3"/>'
        '<path fill="{accent}" d="M22 1 24 6 29 8 24 10 22 15 20 10 15 8 20 6Z"/></g>'
    ),
    "folder": (
        '<g transform="rotate(-10 16 16)">'
        '<path fill="{accent}" d="M4 6q0-2 3-2h19q2 0 2 2v17H4Z"/>'
        '<path fill="white" d="M6 8h20v10H6Z"/></g>'
        '<path fill="{ink}" d="M2 10q0-2 3-2h7l3.5 4H28q2 0 2 3v10q0 2-3 2H5q-3 0-3-3Z"/>'
        '<path d="M7 21h6" stroke="{highlight}" stroke-width="2.8"/>'
    ),
    "cash": (
        '<rect transform="rotate(10 16 16)" x="6" y="4" width="23" height="18" rx="4" fill="{accent}"/>'
        '<g transform="rotate(-6 16 16)">'
        '<rect x="2" y="10" width="26" height="17" rx="3.5" fill="{ink}"/>'
        '<path d="M3 15h24" stroke="white" stroke-width="2.4"/>'
        '<circle cx="21" cy="21.5" r="2.6" fill="{highlight}"/></g>'
    ),
    "home": (
        '<path d="M3 14 17 3l13 11-3 3-10-8L6 17Z" fill="{accent}" transform="translate(1 -2)"/>'
        '<path d="M3 16 15 6l12 10v10q0 2-2 2H5q-2 0-2-2Z" fill="{ink}"/>'
        '<path d="M12 28v-9h6v9" fill="{highlight}"/>'
    ),
    "chat": (
        '<path fill="{accent}" d="M7 11Q7 3 18 3h4q8 0 8 8v11l-5-3H14Q7 19 7 11Z"/>'
        '<path fill="{ink}" d="M2 16q0-8 8-8h9q7 0 7 8v3q0 7-8 7h-8l-7 4 1-6q-2-1-2-5Z"/>'
        '<path d="M9 13 7 17v3h4v-4H9l2-3Zm8 0-2 4v3h4v-4h-2l2-3Z" fill="{highlight}"/>'
    ),
}

# Sidebar colors are display-only. Saved group colors still drive tags and custom overrides.
GROUP_STYLES = {
    ALL_RECIPIENTS: ("all", "#485a7a", "#6da6ff", "#c3cfec"),
    "Male": ("folder", "#3366dc", "#366dff", "#66e1ff"),
    "Female": ("folder", "#d83380", "#f53590", "#ffac96"),
    "Cantonese": ("chat", "#008264", "#00ac81", "#6ef6ac"),
    "Mandarin": ("chat", "#8051db", "#8c4bfe", "#f29aff"),
    "English": ("chat", "#c6550a", "#ff7318", "#ffdf5b"),
    "Cash": ("cash", "#037d96", "#00a1c7", "#6ff9ed"),
    "Live In": ("home", "#d83e50", "#ff4759", "#ffab6a"),
}


def render_svg(svg: str, size: int) -> QPixmap:
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.transparent)
    renderer = QSvgRenderer(QByteArray(svg.encode("utf-8")))
    painter = QPainter(pixmap)
    renderer.render(painter)
    painter.end()
    return pixmap


def svg_pixmap(name: str, color: str = BRAND_BLUE, size: int = 20) -> QPixmap:
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" viewBox="0 0 24 24" '
        f'fill="none" stroke="{color}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        f'{SVG_ICONS[name]}</svg>'
    )
    return render_svg(svg, size)


def resource_path(relative_path: str) -> Path:
    base_path = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
    return base_path / relative_path


def logo_pixmap(size: int) -> QPixmap:
    pixmap = QPixmap(str(resource_path(APP_LOGO_ASSET)))
    if pixmap.isNull():
        return QPixmap()
    return pixmap.scaled(size, size, Qt.KeepAspectRatio, Qt.SmoothTransformation)


class GroupIconLabel(QLabel):
    def __init__(self, shape: str, accent: str, highlight: str, size: int) -> None:
        super().__init__()
        scale = self.devicePixelRatioF()
        body = GROUP_ICONS[shape].format(ink="#6b7a9f", accent=accent, highlight=highlight)
        svg = (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32" '
            f'stroke-linecap="round" stroke-linejoin="round">{body}</svg>'
        )
        pixmap = render_svg(svg, round(size * scale))
        pixmap.setDevicePixelRatio(scale)
        self.setPixmap(pixmap)
        self.setFixedSize(27, 28)
        self.setAlignment(Qt.AlignCenter)


class PreferredWidthFrame(QFrame):
    def __init__(self, preferred_width: int) -> None:
        super().__init__()
        self.preferred_width = preferred_width

    def sizeHint(self) -> QSize:
        hint = super().sizeHint()
        hint.setWidth(self.preferred_width)
        return hint


class ResponsiveRoot(QWidget):
    def minimumSizeHint(self) -> QSize:
        hint = super().minimumSizeHint()
        hint.setWidth(0)
        return hint


class ElidedLabel(QLabel):
    def __init__(self, text: str = "") -> None:
        super().__init__(text)
        self.full_text = text
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

    def setText(self, text: str) -> None:
        self.full_text = text
        self.setToolTip(text)
        super().setText(text)
        self.update()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        text = self.fontMetrics().elidedText(self.full_text, Qt.ElideRight, self.width())
        painter.setPen(self.palette().color(self.foregroundRole()))
        painter.setFont(self.font())
        painter.drawText(self.rect(), self.alignment() | Qt.AlignVCenter, text)


def control_group(label_text: str, control: QWidget) -> QWidget:
    label = QLabel(label_text)
    label.setObjectName("FilterLabel")
    group = QWidget()
    group.setMinimumWidth(0)
    group.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
    layout = QVBoxLayout(group)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(LayoutMetrics.SPACING_XS)
    layout.addWidget(label)
    layout.addWidget(control)
    return group


def configure_combo(combo: QComboBox, minimum_width: int) -> QComboBox:
    combo.setMinimumWidth(0)
    combo.setMinimumContentsLength(8)
    combo.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
    combo.setMinimumHeight(LayoutMetrics.CONTROL_HEIGHT)
    combo.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
    return combo


def text_block_minimum_height(label: QLabel, lines: int) -> int:
    return label.fontMetrics().lineSpacing() * lines + LayoutMetrics.SPACING_SM


def icon_button(text: str, icon: str, role: str = SECONDARY_BUTTON, color: str = "#23314d") -> QPushButton:
    button = mark_button(QPushButton(text), role)
    button.setIcon(QIcon(svg_pixmap(icon, "#ffffff" if role == PRIMARY_BUTTON else color, LayoutMetrics.ICON_SIZE)))
    button.setIconSize(QSize(LayoutMetrics.ICON_SIZE, LayoutMetrics.ICON_SIZE))
    button.setMinimumHeight(LayoutMetrics.PRIMARY_CONTROL_HEIGHT if role == PRIMARY_BUTTON else LayoutMetrics.CONTROL_HEIGHT)
    button.setSizePolicy(QSizePolicy.Minimum, QSizePolicy.Fixed)
    return button


def clear_layout(layout) -> None:
    while layout.count():
        item = layout.takeAt(0)
        if item.widget():
            item.widget().setParent(None)
        elif item.layout():
            clear_layout(item.layout())


def fluid_ratio(width: int, narrow: int = 720, wide: int = 1400) -> float:
    if width <= narrow:
        return 0.0
    if width >= wide:
        return 1.0
    return (width - narrow) / (wide - narrow)


def fluid_value(width: int, narrow_value: int, wide_value: int, narrow: int = 720, wide: int = 1400) -> int:
    ratio = fluid_ratio(width, narrow, wide)
    return round(narrow_value + (wide_value - narrow_value) * ratio)


def clamp(value: int, minimum: int, maximum: int) -> int:
    return max(minimum, min(maximum, value))


def is_checked_state(value) -> bool:
    return getattr(value, "value", value) == Qt.Checked.value


def accessible_group_text_color(color: str) -> str:
    candidate = QColor(color)
    def luminance(value: QColor) -> float:
        channels = []
        for channel in (value.redF(), value.greenF(), value.blueF()):
            channels.append(channel / 12.92 if channel <= 0.04045 else ((channel + 0.055) / 1.055) ** 2.4)
        return 0.2126 * channels[0] + 0.7152 * channels[1] + 0.0722 * channels[2]

    while (1.05 / (luminance(candidate) + 0.05)) < 4.5:
        candidate = candidate.darker(112)
    return candidate.name()


class RecipientTableDelegate(QStyledItemDelegate):
    def paint(self, painter: QPainter, option, index) -> None:
        painter.save()
        rect = option.rect
        selected = bool(option.state & QStyle.State_Selected)
        if selected:
            fill = QColor(BRAND_SELECTION)
        elif index.row() % 2:
            fill = QColor("#f8fbff")
        else:
            fill = QColor("#ffffff")
        painter.fillRect(rect, fill)
        painter.setPen(QPen(QColor("#e7edf6"), 1))
        painter.drawLine(rect.bottomLeft(), rect.bottomRight())

        if index.column() == 0:
            check_state = index.data(Qt.CheckStateRole)
            checked = is_checked_state(check_state)
            box_size = 20
            box = QRect(
                rect.x() + (rect.width() - box_size) // 2,
                rect.y() + (rect.height() - box_size) // 2,
                box_size,
                box_size,
            )
            painter.setRenderHint(QPainter.Antialiasing)
            if checked:
                painter.setBrush(QColor(BRAND_BLUE))
                painter.setPen(QPen(QColor(BRAND_BLUE), 1))
                painter.drawRoundedRect(box, 5, 5)
                painter.setPen(QPen(QColor("#ffffff"), 2))
                painter.drawLine(box.left() + 5, box.center().y(), box.left() + 9, box.bottom() - 6)
                painter.drawLine(box.left() + 9, box.bottom() - 6, box.right() - 5, box.top() + 6)
            else:
                painter.setBrush(QColor("#ffffff"))
                painter.setPen(QPen(QColor("#cbd6e6"), 1.4))
                painter.drawRoundedRect(box.adjusted(1, 1, -1, -1), 5, 5)
            painter.restore()
            return

        super().paint(painter, option, index)
        painter.restore()

    def editorEvent(self, event, model, option, index) -> bool:
        if index.column() != 0 or event.type() not in (QEvent.MouseButtonRelease, QEvent.KeyPress):
            return super().editorEvent(event, model, option, index)
        if event.type() == QEvent.KeyPress and event.key() not in (Qt.Key_Space, Qt.Key_Select):
            return False
        current = index.data(Qt.CheckStateRole)
        model.setData(index, Qt.Unchecked if is_checked_state(current) else Qt.Checked, Qt.CheckStateRole)
        return True


class GroupRowWidget(QWidget):
    def __init__(self, color: str) -> None:
        super().__init__()
        self.color = QColor(color)
        self.active = False
        self.hovered = False
        self.setAttribute(Qt.WA_Hover, True)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        compact = self.width() < 160
        self.findChild(QLabel, "GroupCountBadge").setVisible(not compact)
        self.findChild(QLabel, "GroupIcon").setVisible(not compact)

    def set_active(self, active: bool) -> None:
        if self.active != active:
            self.active = active
            badge = self.findChild(QLabel, "GroupCountBadge")
            if badge:
                if active:
                    badge.setStyleSheet(f"color: {badge.property('groupColor')}; background: white;")
                else:
                    badge.setStyleSheet("")
            self.update()

    def enterEvent(self, event) -> None:
        self.hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        self.hovered = False
        self.update()
        super().leaveEvent(event)

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        if not self.active:
            return
        color_weight = 0.15 if self.hovered else 0.1
        background = QColor(
            round(self.color.red() * color_weight + 255 * (1 - color_weight)),
            round(self.color.green() * color_weight + 255 * (1 - color_weight)),
            round(self.color.blue() * color_weight + 255 * (1 - color_weight)),
        )
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setPen(Qt.NoPen)
        painter.setBrush(background)
        painter.drawRoundedRect(self.rect(), 12, 12)


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("PourSend")
        self.setWindowIcon(QIcon(str(resource_path(APP_ICON_ASSET))))
        self.resize(LayoutMetrics.DEFAULT_WINDOW)
        self.setMinimumSize(LayoutMetrics.MIN_WINDOW)
        self.recipients, self.groups, self.settings, load_error = load_recipient_data()
        self.group_tree = normalize_group_tree(
            self.groups, self.settings.get("group_tree"), self.settings.get("group_colors")
        )
        self.settings["group_tree"] = serialize_group_tree(self.group_tree)
        self.group_selections = self.load_group_selections()
        self.group_colors = ensure_group_colors(self.groups, self.settings.get("group_colors"))
        self.persist_group_colors()
        self.setAcceptDrops(True)
        self.recent_group = DEFAULT_GROUP
        self.last_imported_numbers: list[str | dict] = []
        self._building_table = False
        self._building_groups = False
        apply_app_theme(QApplication.instance())
        self._build_ui()
        self.restore_window_geometry()
        QApplication.instance().installEventFilter(self)
        self.refresh_group_list()
        self.refresh_table()
        if load_error:
            QMessageBox.warning(self, "Local data", load_error)

    def _build_ui(self) -> None:
        app_icon = QLabel()
        self.app_icon = app_icon
        app_icon.setObjectName("AppIcon")
        app_icon.setAlignment(Qt.AlignCenter)
        app_icon.setFixedSize(LayoutMetrics.LOGO_SIZE, LayoutMetrics.LOGO_SIZE)
        app_icon.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        app_icon.setScaledContents(False)
        app_icon.setPixmap(logo_pixmap(LayoutMetrics.LOGO_SIZE))
        title = QLabel("PourSend")
        self.brand_title = title
        title.setObjectName("AppTitle")

        self.search = QLineEdit()
        self.search.setObjectName("SearchField")
        self.search.setPlaceholderText("Search recipients...")
        self.search.setClearButtonEnabled(True)
        self.search.setMinimumWidth(LayoutMetrics.SEARCH_MIN_WIDTH)
        self.search.setMaximumWidth(LayoutMetrics.SEARCH_MAX_WIDTH)
        self.search.setMinimumHeight(LayoutMetrics.CONTROL_HEIGHT)
        self.search.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.search.addAction(QIcon(svg_pixmap("search", BRAND_BLUE, 18)), QLineEdit.LeadingPosition)
        self.search.textChanged.connect(self.refresh_table)

        self.sort_field_combo = QComboBox()
        self.sort_field_combo.addItem("Recently Added", SORT_RECENT)
        self.sort_field_combo.addItem("Phone Number", SORT_PHONE)
        self.sort_field_combo.addItem("Group", SORT_GROUP)
        configure_combo(self.sort_field_combo, LayoutMetrics.SORT_FIELD_MIN_WIDTH)

        self.sort_direction_combo = QComboBox()
        self.sort_direction_combo.addItem("Ascending", False)
        self.sort_direction_combo.addItem("Descending", True)
        configure_combo(self.sort_direction_combo, LayoutMetrics.SORT_DIRECTION_MIN_WIDTH)

        add_button = icon_button(COMMAND_LABELS["add"][0], "add", PRIMARY_BUTTON)
        paste_button = icon_button(COMMAND_LABELS["paste"][0], "clipboard")
        more_button = icon_button(COMMAND_LABELS["more"][0], "more", SUBTLE_BUTTON)
        add_button.clicked.connect(self.add_person)
        paste_button.clicked.connect(self.paste_list)

        more_menu = QMenu(more_button)
        more_menu.addAction("Settings", lambda: self.settings_dialog.exec())
        more_menu.addSeparator()
        more_menu.addAction("Import File", self.import_csv)
        more_menu.addAction("Export", self.export_recipients)
        more_menu.addSeparator()
        more_menu.addAction("Undo Last Import", self.undo_last_import)
        more_menu.addSeparator()
        more_menu.addAction("Import Backup", self.import_backup)
        more_menu.addAction("Export Backup", self.export_backup)
        more_menu.addSeparator()
        more_menu.addAction("About PourSend", self.show_about)
        more_menu.addSeparator()
        more_menu.addAction("Clear All Data", self.clear_all)
        more_button.setMenu(more_menu)
        self.more_button = more_button

        self.group_list = QListWidget()
        self.group_list.setAccessibleName("Groups")
        self.group_list.currentItemChanged.connect(self.group_changed)
        self.group_list.setMinimumWidth(0)
        self.group_list.setSpacing(LayoutMetrics.LIST_ITEM_SPACING)
        self.group_list.setResizeMode(QListWidget.Adjust)
        self.group_list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.group_list.setSelectionMode(QAbstractItemView.SingleSelection)
        self.group_list.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.group_list.setContextMenuPolicy(Qt.CustomContextMenu)
        self.group_list.customContextMenuRequested.connect(self.show_group_context_menu)
        self.group_list.installEventFilter(self)

        self.create_subgroup_actions = []
        group_title = QLabel("Groups")
        group_title.setObjectName("SectionTitle")
        top_new_group_button = mark_button(QPushButton("+"), SECONDARY_BUTTON)
        top_new_group_button.setObjectName("IconButton")
        top_new_group_button.setFixedSize(LayoutMetrics.ICON_BUTTON_SIZE, LayoutMetrics.ICON_BUTTON_SIZE)
        top_new_group_button.setToolTip("New Group")
        top_group_create_menu = QMenu(self)
        top_group_create_menu.addAction("Create Top-Level Group", lambda: self.create_group())
        self.create_subgroup_actions.append(top_group_create_menu.addAction("Create Subgroup", self.create_subgroup))
        top_new_group_button.setMenu(top_group_create_menu)
        group_header = QHBoxLayout()
        group_header.setContentsMargins(0, 0, 9, 0)
        group_header.setSpacing(LayoutMetrics.SPACING_SM)
        group_header.addWidget(group_title)
        group_header.addStretch(1)
        group_header.addWidget(top_new_group_button)
        group_tools = QVBoxLayout()
        self.group_tools_layout = group_tools
        group_tools.setContentsMargins(
            LayoutMetrics.SIDEBAR_PADDING,
            LayoutMetrics.SIDEBAR_PADDING,
            LayoutMetrics.SIDEBAR_PADDING,
            LayoutMetrics.SIDEBAR_PADDING,
        )
        group_tools.setSpacing(LayoutMetrics.SPACING_MD)
        group_tools.addLayout(group_header)
        group_tools.addWidget(self.group_list, stretch=1)
        sidebar = PreferredWidthFrame(LayoutMetrics.SIDEBAR_PREFERRED_WIDTH)
        self.sidebar = sidebar
        sidebar.setObjectName("Sidebar")
        sidebar.setMinimumWidth(LayoutMetrics.SIDEBAR_MIN_WIDTH)
        sidebar.setMaximumWidth(LayoutMetrics.SIDEBAR_MAX_WIDTH)
        sidebar.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Expanding)
        sidebar.setLayout(group_tools)

        self.command_buttons = [
            ("add", add_button),
            ("paste", paste_button),
            ("more", more_button),
        ]
        self.command_icons = {key: button.icon() for key, button in self.command_buttons}
        self.command_bar = QGridLayout()
        self.command_bar.setContentsMargins(0, 0, 0, 0)
        self.command_bar.setHorizontalSpacing(LayoutMetrics.SPACING_XS)
        self.command_bar.setVerticalSpacing(LayoutMetrics.SPACING_XS)
        self.command_bar_built = False

        brand = QWidget()
        self.brand = brand
        brand.setObjectName("BrandLockup")
        brand.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        self.brand_layout = QHBoxLayout(brand)
        self.brand_layout.setContentsMargins(0, 0, 0, 0)
        self.brand_layout.setSpacing(LayoutMetrics.BRAND_GAP)
        self.brand_layout.addWidget(app_icon)
        self.brand_layout.addWidget(title, alignment=Qt.AlignVCenter)
        brand.setFixedSize(brand.sizeHint())

        command_widget = QWidget()
        self.command_widget = command_widget
        command_widget.setSizePolicy(QSizePolicy.Minimum, QSizePolicy.Fixed)
        command_widget.setLayout(self.command_bar)

        header = QFrame()
        self.header = header
        header.setObjectName("Header")
        header.setMinimumHeight(LayoutMetrics.HEADER_MIN_HEIGHT)
        header.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Minimum)
        self.header_layout = QHBoxLayout(header)
        self.header_layout.setContentsMargins(
            LayoutMetrics.HEADER_MARGIN_X,
            LayoutMetrics.HEADER_MARGIN_Y,
            LayoutMetrics.HEADER_MARGIN_RIGHT,
            LayoutMetrics.HEADER_MARGIN_Y,
        )
        self.header_layout.setSpacing(LayoutMetrics.SPACING_LG)
        self.header_layout.addWidget(brand)
        self.header_layout.addWidget(self.search, stretch=2)
        self.header_layout.addWidget(command_widget)

        self.workspace_title = ElidedLabel("All Recipients")
        self.workspace_title.setObjectName("WorkspaceTitle")
        self.workspace_title.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        self.workspace_title.setMaximumWidth(LayoutMetrics.PAGE_TITLE_MAX_WIDTH)
        self.workspace_meta = QLabel("")
        self.workspace_meta.setObjectName("CountBadge")
        self.workspace_meta.setAlignment(Qt.AlignCenter)
        self.workspace_meta.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)

        heading_cluster = QWidget()
        heading_cluster.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Fixed)
        heading_cluster_layout = QHBoxLayout(heading_cluster)
        heading_cluster_layout.setContentsMargins(0, 0, 0, 0)
        heading_cluster_layout.setSpacing(LayoutMetrics.SPACING_SM)
        heading_cluster_layout.addWidget(self.workspace_title)
        heading_cluster_layout.addWidget(self.workspace_meta, alignment=Qt.AlignVCenter)

        workspace_heading = QHBoxLayout()
        workspace_heading.setSpacing(LayoutMetrics.SPACING_SM)
        workspace_heading.setContentsMargins(0, 0, 0, 0)
        workspace_heading.addWidget(heading_cluster)
        workspace_heading.addStretch(1)

        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["Select", "Phone", "Groups", "Notes"])
        for column in range(self.table.columnCount()):
            header_item = self.table.horizontalHeaderItem(column)
            if header_item is None:
                continue
            header_item.setTextAlignment(Qt.AlignCenter if column == 0 else Qt.AlignLeft | Qt.AlignVCenter)
        self.table.setAlternatingRowColors(False)
        self.table.setShowGrid(False)
        self.table.setWordWrap(False)
        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setDefaultSectionSize(LayoutMetrics.TABLE_ROW_HEIGHT)
        self.table.setMinimumHeight(LayoutMetrics.TABLE_HEADER_HEIGHT + LayoutMetrics.TABLE_ROW_HEIGHT)
        self.table.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setHorizontalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.table.setContextMenuPolicy(Qt.CustomContextMenu)
        self.table.customContextMenuRequested.connect(self.show_recipient_context_menu)
        self.table.setItemDelegate(RecipientTableDelegate(self.table))
        table_header = self.table.horizontalHeader()
        table_header.setFixedHeight(LayoutMetrics.TABLE_HEADER_HEIGHT)
        table_header.setMinimumSectionSize(72)
        table_header.setSectionResizeMode(0, QHeaderView.Fixed)
        table_header.setSectionResizeMode(1, QHeaderView.Fixed)
        table_header.setSectionResizeMode(2, QHeaderView.Fixed)
        table_header.setSectionResizeMode(3, QHeaderView.Stretch)
        table_header.setSectionsClickable(True)
        table_header.sectionClicked.connect(self.sort_by_column)
        self.table.itemChanged.connect(self.table_item_changed)
        self.table.itemSelectionChanged.connect(self.update_recipient_action_states)
        self.table.itemDoubleClicked.connect(lambda item: self.edit_selected() if item.column() == 1 else None)

        self.empty_state = QWidget()
        self.empty_state.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        empty_outer = QVBoxLayout(self.empty_state)
        empty_outer.setContentsMargins(0, 0, 0, 0)
        empty_outer.setSpacing(0)
        empty_outer.addStretch(1)
        empty_content = QWidget()
        empty_content.setObjectName("EmptyStateContent")
        empty_content.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Maximum)
        empty_layout = QVBoxLayout(empty_content)
        empty_layout.setContentsMargins(0, 0, 0, 0)
        empty_layout.setSpacing(LayoutMetrics.SPACING_LG)
        empty_layout.setAlignment(Qt.AlignCenter)
        self.empty_title = QLabel("No recipients found")
        self.empty_title.setObjectName("EmptyTitle")
        self.empty_subtitle = QLabel("Try changing your search or add a new recipient.")
        self.empty_subtitle.setObjectName("EmptySubtitle")
        self.empty_subtitle.setAlignment(Qt.AlignCenter)
        self.empty_subtitle.setWordWrap(True)
        self.empty_subtitle.setMaximumWidth(LayoutMetrics.EMPTY_TEXT_MAX_WIDTH)
        self.empty_subtitle.setMinimumHeight(text_block_minimum_height(self.empty_subtitle, 2))
        empty_layout.addWidget(self.empty_title, alignment=Qt.AlignCenter)
        empty_layout.addWidget(self.empty_subtitle, alignment=Qt.AlignCenter)
        self.empty_actions = QWidget()
        empty_actions_layout = QHBoxLayout(self.empty_actions)
        empty_actions_layout.setContentsMargins(0, LayoutMetrics.SPACING_SM, 0, 0)
        empty_actions_layout.setSpacing(LayoutMetrics.SPACING_SM)
        empty_add_button = icon_button("Add Recipient", "add", PRIMARY_BUTTON)
        empty_paste_button = icon_button("Paste List", "clipboard")
        empty_import_button = icon_button("Import File", "file-up")
        empty_add_button.clicked.connect(self.add_person)
        empty_paste_button.clicked.connect(self.paste_list)
        empty_import_button.clicked.connect(self.import_csv)
        empty_actions_layout.addWidget(empty_add_button)
        empty_actions_layout.addWidget(empty_paste_button)
        empty_actions_layout.addWidget(empty_import_button)
        empty_layout.addWidget(self.empty_actions, alignment=Qt.AlignCenter)
        empty_outer.addWidget(empty_content, alignment=Qt.AlignCenter)
        empty_outer.addStretch(1)

        self.table_stack = QStackedWidget()
        self.table_stack.setMinimumWidth(0)
        self.table_stack.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Expanding)
        self.table_stack.addWidget(self.table)
        self.table_stack.addWidget(self.empty_state)

        self.phone_format_combo = QComboBox()
        for format_key, label in PHONE_FORMATS:
            self.phone_format_combo.addItem(label, format_key)
        configure_combo(self.phone_format_combo, LayoutMetrics.PHONE_FORMAT_MIN_WIDTH)
        saved_format = self.settings.get("phone_format")
        for index in range(self.phone_format_combo.count()):
            if self.phone_format_combo.itemData(index) == saved_format:
                self.phone_format_combo.setCurrentIndex(index)
                break
        self.phone_format_combo.currentIndexChanged.connect(self.phone_format_changed)

        self.copy_scope_combo = QComboBox()
        self.copy_scope_combo.addItem("Checked or all visible", "auto")
        self.copy_scope_combo.addItem("Checked Numbers", SCOPE_SELECTION)
        self.copy_scope_combo.addItem("Current Search", SCOPE_SEARCH)
        self.copy_scope_combo.setToolTip("Choose which recipients the Copy action uses.")
        configure_combo(self.copy_scope_combo, LayoutMetrics.COPY_SCOPE_MIN_WIDTH)
        self.copy_format_combo = QComboBox()
        self.copy_format_combo.addItem("Displayed Number", COPY_DISPLAYED)
        self.copy_format_combo.addItem("Digits Only", COPY_DIGITS)
        self.copy_format_combo.addItem("E.164", COPY_E164)
        self.copy_format_combo.setToolTip("Choose how phone numbers are formatted when copied.")
        configure_combo(self.copy_format_combo, LayoutMetrics.COPY_FORMAT_MIN_WIDTH)
        self.restore_view_settings()
        for combo in (self.sort_field_combo, self.sort_direction_combo, self.copy_scope_combo, self.copy_format_combo):
            combo.currentIndexChanged.connect(self.view_settings_changed)
        self.settings_dialog = QDialog(self)
        self.settings_dialog.setWindowTitle("Settings")
        self.settings_dialog.setMinimumWidth(320)
        settings_layout = QVBoxLayout(self.settings_dialog)
        for field in (
            control_group("Sort", self.sort_field_combo),
            control_group("Order", self.sort_direction_combo),
            control_group("Phone Format", self.phone_format_combo),
            control_group("Copy Scope", self.copy_scope_combo),
            control_group("Copy Format", self.copy_format_combo),
        ):
            settings_layout.addWidget(field)
        done = mark_button(QPushButton("Done"), PRIMARY_BUTTON)
        done.clicked.connect(self.settings_dialog.accept)
        settings_layout.addWidget(done)

        self.action_bar = QFrame()
        self.action_bar.setObjectName("ActionBar")
        action_layout = QHBoxLayout(self.action_bar)
        action_layout.setContentsMargins(LayoutMetrics.SPACING_MD, LayoutMetrics.SPACING_SM, LayoutMetrics.SPACING_MD, LayoutMetrics.SPACING_SM)
        action_layout.setSpacing(LayoutMetrics.SPACING_SM)
        self.select_all_button = mark_button(QPushButton("Select All"), SUBTLE_BUTTON)
        self.deselect_all_button = mark_button(QPushButton("Clear"), SUBTLE_BUTTON)
        self.select_all_button.clicked.connect(lambda: self.set_all_visible(True))
        self.deselect_all_button.clicked.connect(lambda: self.set_all_visible(False))
        self.bulk_copy_button = icon_button("Copy All (0)", "copy", PRIMARY_BUTTON)
        self.bulk_copy_button.clicked.connect(self.copy_selected)
        self.copy_feedback = QTimer(self)
        self.copy_feedback.setSingleShot(True)
        self.copy_feedback.timeout.connect(self.update_copy_button)
        action_layout.addWidget(self.select_all_button)
        action_layout.addWidget(self.deselect_all_button)
        action_layout.addStretch()
        action_layout.addWidget(self.bulk_copy_button)

        self.recipient_actions_button = icon_button("Actions", "more", SUBTLE_BUTTON)
        self.recipient_actions_button.setToolTip("Recipient actions")
        self.recipient_actions_menu = QMenu(self.recipient_actions_button)

        self.menu_edit_action = self.recipient_actions_menu.addAction("Edit Recipient")
        self.menu_edit_action.triggered.connect(lambda _checked=False: self.edit_selected())
        self.menu_delete_recipient_action = self.recipient_actions_menu.addAction("Delete Recipient...")
        self.menu_delete_recipient_action.triggered.connect(lambda _checked=False: self.delete_highlighted_recipient())
        self.recipient_actions_menu.addSeparator()
        self.menu_select_all_action = self.recipient_actions_menu.addAction("Select All")
        self.menu_select_all_action.triggered.connect(lambda _checked=False: self.set_all_visible(True))
        self.menu_clear_selection_action = self.recipient_actions_menu.addAction("Clear Selection")
        self.menu_clear_selection_action.triggered.connect(lambda _checked=False: self.set_all_visible(False))
        self.recipient_actions_menu.addSeparator()
        self.menu_copy_checked_action = self.recipient_actions_menu.addAction("Copy Selected")
        self.menu_copy_checked_action.triggered.connect(lambda _checked=False: self.copy_checked_recipients())
        self.menu_add_checked_action = self.recipient_actions_menu.addAction("Add to Group")
        self.menu_add_checked_action.triggered.connect(lambda _checked=False: self.assign_checked_to_group())
        self.menu_set_groups_action = self.recipient_actions_menu.addAction("Set Groups")
        self.menu_set_groups_action.triggered.connect(lambda _checked=False: self.batch_edit_checked())
        self.menu_remove_checked_action = self.recipient_actions_menu.addAction("Remove from Group")
        self.menu_remove_checked_action.triggered.connect(lambda _checked=False: self.remove_checked_from_current_group())
        self.menu_delete_selected_action = self.recipient_actions_menu.addAction("Delete Selected...")
        self.menu_delete_selected_action.triggered.connect(lambda _checked=False: self.delete_selected())
        self.recipient_actions_button.setMenu(self.recipient_actions_menu)
        workspace_heading.addWidget(self.recipient_actions_button, alignment=Qt.AlignRight | Qt.AlignVCenter)

        workspace = QFrame()
        workspace.setObjectName("Workspace")
        workspace.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.workspace_layout = QVBoxLayout(workspace)
        self.workspace_layout.setContentsMargins(
            LayoutMetrics.PANEL_MARGIN_X,
            LayoutMetrics.PANEL_MARGIN_Y,
            LayoutMetrics.PANEL_MARGIN_X,
            LayoutMetrics.PANEL_MARGIN_Y,
        )
        self.workspace_layout.setSpacing(LayoutMetrics.SPACING_LG)
        self.workspace_layout.addLayout(workspace_heading)
        self.workspace_layout.addWidget(self.table_stack, stretch=1)

        self.body_layout = QHBoxLayout()
        self.body_layout.setContentsMargins(
            LayoutMetrics.PAGE_MARGIN_X,
            LayoutMetrics.PAGE_MARGIN_Y,
            LayoutMetrics.PAGE_MARGIN_X,
            LayoutMetrics.PAGE_MARGIN_Y,
        )
        self.body_layout.setSpacing(LayoutMetrics.SPACING_LG)
        self.body_layout.addWidget(sidebar)
        self.body_layout.addWidget(workspace, stretch=1)

        main_layout = QVBoxLayout()
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)
        main_layout.addWidget(header)
        main_layout.addLayout(self.body_layout, stretch=1)

        root = ResponsiveRoot()
        root.setObjectName("AppRoot")
        root.setLayout(main_layout)
        self.main_scroll_area = QScrollArea()
        self.main_scroll_area.setObjectName("MainScrollArea")
        self.main_scroll_area.setWidgetResizable(True)
        self.main_scroll_area.setFrameShape(QFrame.NoFrame)
        self.main_scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.main_scroll_area.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.main_scroll_area.setWidget(root)
        frame = QWidget()
        frame_layout = QVBoxLayout(frame)
        frame_layout.setContentsMargins(0, 0, 0, 0)
        frame_layout.setSpacing(0)
        frame_layout.addWidget(self.main_scroll_area, stretch=1)
        frame_layout.addWidget(self.action_bar)
        self.setCentralWidget(frame)
        self.arrange_responsive_layout()

        self.addAction(self._shortcut("Ctrl+N", self.add_person))

    def _shortcut(self, keys: str, slot) -> QAction:
        action = QAction(self)
        action.setShortcut(QKeySequence(keys))
        action.triggered.connect(slot)
        return action

    def eventFilter(self, watched, event) -> bool:
        if event.type() != QEvent.KeyPress or not self.shortcut_focus_is_inside_window():
            return super().eventFilter(watched, event)

        if watched is self.group_list and event.key() in (Qt.Key_Left, Qt.Key_Right):
            record = record_by_id(self.group_tree, self.current_group_id())
            if record is None:
                return False
            if event.key() == Qt.Key_Left:
                if children_of(self.group_tree, record["id"]) and record.get("expanded", True):
                    self.toggle_group_expanded(record["id"])
                    return True
                if record.get("parent_id"):
                    self.select_group_id(record["parent_id"])
                    return True
            elif children_of(self.group_tree, record["id"]) and not record.get("expanded", True):
                self.toggle_group_expanded(record["id"])
                return True

        if event.matches(QKeySequence.Paste):
            if editable_text_widget_has_focus():
                return False
            self.paste_list()
            return True
        if event.matches(QKeySequence.Find):
            self.search.setFocus()
            return True
        if event.matches(QKeySequence.SelectAll):
            if editable_text_widget_has_focus() or not self.recipient_table_has_focus():
                return False
            self.set_all_visible(True)
            return True
        if event.key() == Qt.Key_A and event.modifiers() == (Qt.ControlModifier | Qt.ShiftModifier):
            if editable_text_widget_has_focus() or not self.recipient_table_has_focus():
                return False
            self.set_all_visible(False)
            return True
        if event.matches(QKeySequence.Undo):
            if editable_text_widget_has_focus():
                return False
            self.undo_last_import()
            return True
        if event.key() == Qt.Key_Delete and event.modifiers() == Qt.NoModifier:
            if editable_text_widget_has_focus() or not self.recipient_table_has_focus():
                return False
            self.delete_highlighted_recipient()
            return True

        return super().eventFilter(watched, event)

    def select_group_id(self, group_id: str) -> None:
        for row in range(self.group_list.count()):
            item = self.group_list.item(row)
            if item.data(Qt.UserRole + 1) == group_id:
                self.group_list.setCurrentRow(row)
                return

    def shortcut_focus_is_inside_window(self) -> bool:
        focused = QApplication.focusWidget()
        return focused is None or focused is self or self.isAncestorOf(focused)

    def recipient_table_has_focus(self) -> bool:
        focused = QApplication.focusWidget()
        return focused is self.table or focused is self.table.viewport() or self.table.isAncestorOf(focused)

    def current_group_filter(self) -> str:
        item = self.group_list.currentItem()
        if item is None:
            return ALL_RECIPIENTS
        return item.data(Qt.UserRole)

    def current_named_group(self) -> str | None:
        group = self.current_group_filter()
        if group == ALL_RECIPIENTS:
            return None
        return group

    def current_group_id(self) -> str | None:
        item = self.group_list.currentItem()
        return item.data(Qt.UserRole + 1) if item is not None else None

    def current_group_scope(self):
        group = self.current_group_filter()
        if group == ALL_RECIPIENTS:
            return ALL_RECIPIENTS
        names = group_scope_names(self.group_tree, self.current_group_id())
        return names or [group]

    def load_group_selections(self) -> dict[str, set[str]]:
        saved = self.settings.get("group_selections")
        if isinstance(saved, dict):
            return {
                str(group): {str(phone) for phone in phones if str(phone)}
                for group, phones in saved.items()
                if isinstance(phones, list)
            }
        legacy_checked = {
            recipient_phone_key(recipient)
            for recipient in self.recipients
            if recipient.get("selected") and recipient_phone_key(recipient)
        }
        return {ALL_RECIPIENTS: legacy_checked} if legacy_checked else {}

    def selected_phone_keys(self, group: str | None = None) -> set[str]:
        return self.group_selections.setdefault(group or self.current_group_filter(), set())

    def sync_current_selection_flags(self, group: str | None = None) -> None:
        group = group or self.current_group_filter()
        selected_keys = self.selected_phone_keys(group)
        scope = set(self.current_group_scope()) if group == self.current_group_filter() and group != ALL_RECIPIENTS else {group}
        for recipient in self.recipients:
            key = recipient_phone_key(recipient)
            recipient["selected"] = bool(
                key
                and key in selected_keys
                and (group == ALL_RECIPIENTS or bool(scope.intersection(valid_recipient_groups(recipient, self.groups))))
            )

    def persist_group_selections(self) -> None:
        valid_scopes = {ALL_RECIPIENTS, *self.groups}
        scopes_by_key: dict[str, set[str]] = {}
        for recipient in self.recipients:
            key = recipient_phone_key(recipient)
            if key:
                memberships = set(valid_recipient_groups(recipient, self.groups))
                scopes = {ALL_RECIPIENTS, *memberships}
                for record in self.group_tree:
                    if memberships.intersection(group_scope_names(self.group_tree, record["id"])):
                        scopes.add(record["name"])
                scopes_by_key[key] = scopes
        serialized: dict[str, list[str]] = {}
        for group, selected_keys in self.group_selections.items():
            if group not in valid_scopes:
                continue
            valid_keys = {key for key in selected_keys if group in scopes_by_key.get(key, set())}
            if valid_keys:
                serialized[group] = sorted(valid_keys)
        self.group_selections = {group: set(keys) for group, keys in serialized.items()}
        if serialized:
            self.settings["group_selections"] = serialized
        else:
            self.settings.pop("group_selections", None)

    def replace_selected_phone_key(self, old_key: str, new_key: str) -> None:
        if not old_key or old_key == new_key:
            return
        for selected_keys in self.group_selections.values():
            if old_key in selected_keys:
                selected_keys.remove(old_key)
                if new_key:
                    selected_keys.add(new_key)

    def discard_selected_phone_keys(self, keys: set[str]) -> None:
        for selected_keys in self.group_selections.values():
            selected_keys.difference_update(keys)

    def persist_group_colors(self) -> None:
        self.group_tree = normalize_group_tree(self.groups, self.group_tree, self.group_colors)
        self.group_colors = {record["name"]: self.group_color(record["name"]) for record in self.group_tree}
        self.settings["group_colors"] = {
            record["id"]: record["color"] for record in self.group_tree if record.get("color")
        }
        self.settings["group_tree"] = serialize_group_tree(self.group_tree)

    def group_color(self, group: str) -> str:
        if group == ALL_RECIPIENTS:
            return resolve_group_color(group, self.group_colors)
        if group == DEFAULT_GROUP:
            return DEFAULT_GROUP_COLOR
        record = record_by_name(self.group_tree, group)
        return resolved_group_color(self.group_tree, record["id"]) if record else resolve_group_color(group, self.group_colors)

    def group_changed(self, _current=None, _previous=None) -> None:
        if self._building_groups:
            return
        self.update_group_row_states()
        self.update_group_action_states()
        self.refresh_table()

    def update_group_action_states(self) -> None:
        record = record_by_id(self.group_tree, self.current_group_id())
        for action in self.create_subgroup_actions:
            action.setEnabled(bool(record and record["name"] != DEFAULT_GROUP and not record.get("parent_id")))

    def preferred_group(self) -> str:
        return preferred_group(self.current_named_group(), self.recent_group, self.groups)

    def group_labels(self) -> dict[str, str]:
        return {name: group_display_path(self.group_tree, name) for name in self.groups}

    def refresh_group_list(self, selected_group: str | None = None) -> None:
        current = selected_group or self.current_group_filter()
        self.groups = collect_groups(self.recipients, self.groups)
        self.group_tree = normalize_group_tree(self.groups, self.group_tree, self.group_colors)
        self.settings["group_tree"] = serialize_group_tree(self.group_tree)
        self._building_groups = True
        self.group_list.clear()
        for label, value in [(ALL_RECIPIENTS_LABEL, ALL_RECIPIENTS)]:
            item = QListWidgetItem("")
            item.setData(Qt.UserRole, value)
            item.setData(Qt.UserRole + 1, None)
            item.setSizeHint(QSize(0, LayoutMetrics.SIDEBAR_ROW_HEIGHT))
            self.group_list.addItem(item)
            self.group_list.setItemWidget(item, self.group_row_widget(label, value, None, 0))
        for record, depth in visible_group_records(self.group_tree):
            group = record["name"]
            if group == DEFAULT_GROUP and not filtered_recipient_indexes(self.recipients, DEFAULT_GROUP):
                continue
            item = QListWidgetItem("")
            item.setData(Qt.UserRole, group)
            item.setData(Qt.UserRole + 1, record["id"])
            item.setSizeHint(QSize(0, LayoutMetrics.SIDEBAR_ROW_HEIGHT))
            self.group_list.addItem(item)
            self.group_list.setItemWidget(item, self.group_row_widget(group, group, record["id"], depth))

        row_to_select = 0
        for row in range(self.group_list.count()):
            if self.group_list.item(row).data(Qt.UserRole) == current:
                row_to_select = row
                break
        self.group_list.setCurrentRow(row_to_select)
        self._building_groups = False
        self.update_group_row_states()
        self.update_group_action_states()

    def group_row_widget(self, label: str, group: str, group_id: str | None, depth: int) -> QWidget:
        color = self.group_color(group)
        row = GroupRowWidget(color)
        row.setObjectName("GroupRow")
        row.setProperty("groupName", group)
        layout = QHBoxLayout(row)
        layout.setContentsMargins(21 * depth, 0, 7, 0)
        layout.setSpacing(7)
        if depth:
            label = group_display_name(self.group_tree, group)
        key = ALL_RECIPIENTS if group == ALL_RECIPIENTS else label
        style = GROUP_STYLES.get(key)
        if style and (group == ALL_RECIPIENTS or color == suggested_group_color(key)):
            shape, icon_color, accent, highlight = style
        else:
            shape = style[0] if style else "folder"
            icon_color = accessible_group_text_color(color)
            accent, highlight = color, QColor(color).lighter(155).name()
        children = children_of(self.group_tree, group_id) if group_id else []
        if children:
            record = record_by_id(self.group_tree, group_id)
            expanded = bool(record and record.get("expanded", True))
            arrow = QPushButton()
            arrow.setObjectName("GroupExpandButton")
            arrow.setIcon(QIcon(svg_pixmap("collapse" if expanded else "expand", "#686f84", 28)))
            arrow.setIconSize(QSize(14, 14))
            arrow.setFixedSize(16, 24)
            arrow.setToolTip("Collapse group" if expanded else "Expand group")
            arrow.setAccessibleName(arrow.toolTip())
            arrow.clicked.connect(lambda _checked=False, value=group_id: self.toggle_group_expanded(value))
            layout.addWidget(arrow)
        else:
            spacer = QWidget()
            spacer.setFixedWidth(16)
            layout.addWidget(spacer)
        icon = GroupIconLabel(shape, accent, highlight, 24 if depth else 26)
        icon.setObjectName("GroupIcon")
        icon.setProperty("groupName", group)
        icon.setProperty("groupColor", icon_color)
        name = ElidedLabel(label)
        name.setObjectName("GroupName")
        name.setProperty("groupColor", icon_color)
        name.setMinimumWidth(0)
        name.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        font = "600 14px" if depth else "700 15px"
        name.setStyleSheet(f"color: {icon_color}; font: {font} 'Segoe UI';")
        name.setToolTip(group_display_path(self.group_tree, group) if depth else label)
        scope = ALL_RECIPIENTS if group == ALL_RECIPIENTS else group_scope_names(self.group_tree, group_id)
        count = QLabel(str(len(filtered_recipient_indexes(self.recipients, scope or [group]))))
        count.setObjectName("GroupCountBadge")
        count.setProperty("groupColor", icon_color)
        count.setAlignment(Qt.AlignCenter)
        count.setFixedHeight(21)
        count.setFixedWidth(max(29, count.fontMetrics().horizontalAdvance(count.text()) + 10))
        layout.addWidget(icon)
        layout.addWidget(name, stretch=1)
        layout.addWidget(count)
        return row

    def update_group_row_states(self) -> None:
        current = self.current_group_filter()
        for row_index in range(self.group_list.count()):
            item = self.group_list.item(row_index)
            row = self.group_list.itemWidget(item)
            if not isinstance(row, GroupRowWidget):
                continue
            group = item.data(Qt.UserRole)
            row.set_active(group == current)

    def toggle_group_expanded(self, group_id: str) -> None:
        record = record_by_id(self.group_tree, group_id)
        if record is None or not children_of(self.group_tree, group_id):
            return
        active = self.current_group_filter()
        record["expanded"] = not record.get("expanded", True)
        self.settings["group_tree"] = serialize_group_tree(self.group_tree)
        save_recipient_data(self.recipients, self.groups, self.settings)
        self.refresh_group_list(active)
        self.refresh_table()

    def refresh_table(self) -> None:
        if self._building_groups:
            return
        self.sync_current_selection_flags()
        query = self.search.text().strip().lower()
        indexes = filtered_recipient_indexes(
            self.recipients,
            self.current_group_scope(),
            query,
            self.current_phone_format(),
            self.sort_field_combo.currentData(),
            self.sort_direction_combo.currentData(),
        )
        phone_format = self.current_phone_format()
        self._building_table = True
        self.table.setUpdatesEnabled(False)
        self.table.blockSignals(True)
        self.table.clearSelection()
        self.table.setCurrentCell(-1, -1)
        self.table.setRowCount(len(indexes))
        for row, index in enumerate(indexes):
            recipient = self.recipients[index]
            self.table.setVerticalHeaderItem(row, QTableWidgetItem(str(index)))
            checked = QTableWidgetItem("")
            checked.setFlags(Qt.ItemIsEnabled | Qt.ItemIsUserCheckable)
            checked.setCheckState(Qt.Checked if recipient.get("selected") else Qt.Unchecked)
            checked.setTextAlignment(Qt.AlignCenter)
            self.table.setItem(row, 0, checked)
            phone_item = QTableWidgetItem(format_phone_number(recipient.get("phone", ""), phone_format))
            phone_item.setIcon(QIcon(svg_pixmap("phone", BRAND_BLUE, 18)))
            phone_font = phone_item.font()
            phone_font.setBold(True)
            phone_item.setFont(phone_font)
            phone_item.setFlags(phone_item.flags() & ~Qt.ItemIsEditable)
            _, status = normalize_us_phone(recipient.get("phone", ""))
            phone_item.setToolTip(recipient.get("phone", "") if status == "Valid" else status)
            if status != "Valid":
                phone_item.setForeground(QColor("#b42318"))
            phone_item.setTextAlignment(Qt.AlignLeft | Qt.AlignVCenter)
            self.table.setItem(row, 1, phone_item)
            self.table.setCellWidget(row, 2, self.group_tags_widget(valid_recipient_groups(recipient, self.groups)))
            notes_item = QTableWidgetItem(recipient.get("notes", ""))
            notes_item.setToolTip(notes_item.text())
            notes_item.setTextAlignment(Qt.AlignLeft | Qt.AlignVCenter)
            self.table.setItem(row, 3, notes_item)
        self.table.blockSignals(False)
        self.table.setUpdatesEnabled(True)
        self._building_table = False
        has_visible_recipients = bool(indexes)
        has_recipients = bool(self.recipients)
        self.table_stack.setCurrentWidget(self.table if has_visible_recipients else self.empty_state)
        empty_title, empty_subtitle = empty_state_message(query, has_recipients)
        self.empty_title.setText(empty_title)
        self.empty_subtitle.setText(empty_subtitle)
        self.empty_actions.setVisible(not has_recipients)
        self.resize_table_columns()
        self.update_counts()

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self.arrange_responsive_layout()
        if hasattr(self, "table"):
            self.resize_table_columns()

    def arrange_responsive_layout(self) -> None:
        width = self.responsive_width()
        self.update_brand_lockup()
        if hasattr(self, "command_bar"):
            self.arrange_command_bar()
        if hasattr(self, "header_layout"):
            margin_x = fluid_value(width, LayoutMetrics.SPACING_LG, LayoutMetrics.HEADER_MARGIN_X)
            margin_y = fluid_value(width, LayoutMetrics.SPACING_SM, LayoutMetrics.HEADER_MARGIN_Y)
            self.header_layout.setContentsMargins(margin_x, margin_y, margin_x, margin_y)
            self.header_layout.setSpacing(fluid_value(width, LayoutMetrics.SPACING_SM, LayoutMetrics.SPACING_LG))
        if hasattr(self, "header"):
            logo_size = self.app_icon.height() if hasattr(self, "app_icon") else LayoutMetrics.LOGO_SIZE
            self.header.setMinimumHeight(max(LayoutMetrics.HEADER_MIN_HEIGHT, logo_size + margin_y * 2))
        if hasattr(self, "body_layout"):
            if hasattr(self, "sidebar"):
                sidebar_width = clamp(
                    round(width * 0.225),
                    252 if width >= 560 else 152,
                    LayoutMetrics.SIDEBAR_PREFERRED_WIDTH,
                )
                self.sidebar.setMinimumWidth(sidebar_width)
                self.sidebar.setMaximumWidth(sidebar_width)
            if hasattr(self, "group_tools_layout"):
                sidebar_padding = fluid_value(width, LayoutMetrics.SPACING_XXS, LayoutMetrics.SIDEBAR_PADDING)
                self.group_tools_layout.setContentsMargins(sidebar_padding, 13, sidebar_padding, 10)
            margin_x = fluid_value(width, LayoutMetrics.SPACING_XS, LayoutMetrics.PAGE_MARGIN_X)
            margin_y = fluid_value(width, LayoutMetrics.SPACING_SM, LayoutMetrics.PAGE_MARGIN_Y)
            self.body_layout.setContentsMargins(margin_x, margin_y, margin_x, margin_y)
            self.body_layout.setSpacing(fluid_value(width, LayoutMetrics.SPACING_SM, LayoutMetrics.SPACING_LG))
        if hasattr(self, "workspace_layout"):
            margin_x = fluid_value(width, LayoutMetrics.SPACING_MD, LayoutMetrics.PANEL_MARGIN_X)
            margin_y = fluid_value(width, LayoutMetrics.SPACING_MD, LayoutMetrics.PANEL_MARGIN_Y)
            self.workspace_layout.setContentsMargins(margin_x, margin_y, margin_x, margin_y)
            self.workspace_layout.setSpacing(fluid_value(width, LayoutMetrics.SPACING_MD, LayoutMetrics.SPACING_LG))
        if hasattr(self, "recipient_actions_button"):
            self.recipient_actions_button.setText("Actions" if width >= 760 else "")
            self.workspace_meta.setVisible(width >= 650)

    def responsive_width(self) -> int:
        if hasattr(self, "main_scroll_area") and self.main_scroll_area.isVisible():
            return self.main_scroll_area.viewport().width()
        return self.width()

    def update_brand_lockup(self) -> None:
        if not hasattr(self, "app_icon"):
            return
        width = self.responsive_width()
        self.brand_title.setVisible(width >= 560)
        logo_size = fluid_value(width, LayoutMetrics.LOGO_MIN_SIZE, LayoutMetrics.LOGO_SIZE)
        self.app_icon.setFixedSize(logo_size, logo_size)
        self.app_icon.setPixmap(logo_pixmap(logo_size))
        self.brand_layout.setSpacing(fluid_value(width, LayoutMetrics.SPACING_XS, LayoutMetrics.BRAND_GAP))
        self.brand.setFixedSize(self.brand.sizeHint())

    def arrange_command_bar(self) -> None:
        if not self.command_bar_built:
            clear_layout(self.command_bar)
            for index, (_key, button) in enumerate(self.command_buttons):
                self.command_bar.addWidget(button, 0, index)
            self.command_bar_built = True
        width = self.responsive_width()
        self.command_bar.setHorizontalSpacing(fluid_value(width, LayoutMetrics.SPACING_XXS, LayoutMetrics.SPACING_XS))
        for key, button in self.command_buttons:
            full_label, compact_label = COMMAND_LABELS[key]
            button_width = LayoutMetrics.BUTTON_MIN_WIDTHS[key] if width >= 860 else (
                82 if width >= 680 else LayoutMetrics.BUTTON_MINIMUM_WIDTHS[key]
            )
            button.setMinimumWidth(button_width)
            button.setMaximumWidth(button_width)
            button.setText(full_label if width >= 860 else compact_label if width >= 680 else "")
            button.setIcon(self.command_icons[key])
            button.setToolTip(full_label)
            self.set_dynamic_property(button, "responsiveCommand", button_width < LayoutMetrics.BUTTON_MIN_WIDTHS[key])

    def set_dynamic_property(self, widget: QWidget, name: str, value: bool) -> None:
        if widget.property(name) == value:
            return
        widget.setProperty(name, value)
        widget.style().unpolish(widget)
        widget.style().polish(widget)

    def update_recipient_action_states(self) -> None:
        if not hasattr(self, "menu_select_all_action"):
            return
        visible_indexes = self.visible_indexes()
        checked_indexes = set(self.checked_recipient_indexes())
        visible_checked = sum(1 for index in visible_indexes if index in checked_indexes)
        total_checked = len(checked_indexes)
        has_visible = bool(visible_indexes)
        has_highlighted = self.selected_visible_index() is not None
        all_visible_checked = has_visible and visible_checked == len(visible_indexes)

        self.select_all_button.setEnabled(has_visible and not all_visible_checked)
        self.deselect_all_button.setEnabled(visible_checked > 0)
        self.update_copy_button()
        self.menu_select_all_action.setEnabled(has_visible and not all_visible_checked)
        self.menu_clear_selection_action.setEnabled(visible_checked > 0)
        self.menu_edit_action.setEnabled(has_highlighted)
        self.menu_delete_recipient_action.setEnabled(has_highlighted)
        self.menu_copy_checked_action.setEnabled(visible_checked > 0)
        for action in (
            self.menu_add_checked_action,
            self.menu_set_groups_action,
            self.menu_remove_checked_action,
            self.menu_delete_selected_action,
        ):
            action.setEnabled(total_checked > 0)

        self.recipient_actions_button.setVisible(has_visible or total_checked > 0)

    def sort_by_column(self, column: int) -> None:
        field = {1: SORT_PHONE, 2: SORT_GROUP}.get(column)
        if field is None:
            return
        if self.sort_field_combo.currentData() == field:
            self.sort_direction_combo.setCurrentIndex(1 - self.sort_direction_combo.currentIndex())
        else:
            self.sort_field_combo.setCurrentIndex(self.sort_field_combo.findData(field))


    def resize_table_columns(self) -> None:
        viewport_width = self.table.viewport().width()
        if viewport_width <= 0:
            return
        ratio = fluid_ratio(self.width())
        self.table.horizontalHeader().setMinimumSectionSize(fluid_value(self.width(), 44, 72))
        select_width = fluid_value(self.width(), 64, LayoutMetrics.TABLE_SELECT_WIDTH)
        group_min = LayoutMetrics.TABLE_GROUP_MIN_WIDTH
        group_max = fluid_value(self.width(), group_min, LayoutMetrics.TABLE_GROUP_MAX_WIDTH)
        notes_min = fluid_value(self.width(), 72, LayoutMetrics.TABLE_NOTES_MIN_WIDTH)
        group_ratio = 0.45 + (0.72 - 0.45) * ratio
        phone_width = max(180, self.table.fontMetrics().horizontalAdvance("+1 (888) 888-8888") + 58)
        available_for_flexible_columns = max(0, viewport_width - select_width - phone_width - 4)
        group_width = min(group_max, max(group_min, int(available_for_flexible_columns * group_ratio)))
        if group_width + notes_min > available_for_flexible_columns:
            group_width = max(group_min, available_for_flexible_columns - notes_min)
        self.table.setColumnWidth(0, select_width)
        self.table.setColumnWidth(1, phone_width)
        self.table.setColumnWidth(2, group_width)
        self.table.updateGeometries()
        self.table.viewport().update()

    def restore_window_geometry(self) -> None:
        saved = self.settings.get("window_geometry")
        if not isinstance(saved, dict):
            return
        try:
            width = int(saved.get("width", 0))
            height = int(saved.get("height", 0))
            x = int(saved.get("x", 0))
            y = int(saved.get("y", 0))
        except (TypeError, ValueError):
            return
        if width < LayoutMetrics.MIN_WINDOW.width() or height < LayoutMetrics.MIN_WINDOW.height():
            return
        rect = QRect(x, y, width, height)
        screen = self.screen() or QGuiApplication.primaryScreen()
        if not self.window_rect_intersects_visible_screen(rect):
            if screen is None:
                return
            available = screen.availableGeometry()
            rect.moveCenter(available.center())
            rect.moveTopLeft(available.topLeft() if not available.intersects(rect) else rect.topLeft())
        self.setGeometry(rect)
        if saved.get("maximized") is True:
            self.showMaximized()

    def window_rect_intersects_visible_screen(self, rect: QRect) -> bool:
        for screen in QGuiApplication.screens():
            if screen.availableGeometry().intersects(rect):
                return True
        return False

    def save_window_geometry(self) -> None:
        geometry = self.normalGeometry() if self.isMaximized() else self.geometry()
        if geometry.width() <= 0 or geometry.height() <= 0:
            return
        self.settings["window_geometry"] = {
            "x": geometry.x(),
            "y": geometry.y(),
            "width": geometry.width(),
            "height": geometry.height(),
            "maximized": self.isMaximized(),
        }
        save_recipient_data(self.recipients, self.groups, self.settings)

    def closeEvent(self, event) -> None:
        self.save_window_geometry()
        super().closeEvent(event)

    def group_tags_widget(self, groups: list[str]) -> QWidget:
        container = QWidget()
        layout = QHBoxLayout(container)
        layout.setContentsMargins(6, 2, 6, 2)
        layout.setSpacing(6)
        memberships = valid_recipient_groups({"groups": groups})
        current = self.current_named_group()
        if current in memberships:
            memberships = [current, *(group for group in memberships if group != current)]
        paths = [group_display_path(self.group_tree, group) for group in memberships]
        container.setToolTip("\n".join(paths))
        shown = 1 if len(memberships) > 2 else len(memberships)
        for group, path in zip(memberships[:shown], paths):
            tag = QLabel(path)
            tag.setTextFormat(Qt.PlainText)
            tag.setObjectName("GroupTag")
            tag.setProperty("groupName", group)
            tag.setToolTip(container.toolTip())
            color = accessible_group_text_color(self.group_color(group))
            tag.setStyleSheet(f"background: {color}; color: white;")
            tag.setFixedHeight(LayoutMetrics.BADGE_HEIGHT)
            tag.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
            layout.addWidget(tag)
        if len(memberships) > shown:
            more = QLabel(f"+{len(memberships) - shown}")
            more.setToolTip(container.toolTip())
            more.setObjectName("GroupTag")
            more.setFixedHeight(LayoutMetrics.BADGE_HEIGHT)
            more.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
            layout.addWidget(more)
        layout.addStretch(1)
        return container

    def table_item_changed(self, item: QTableWidgetItem) -> None:
        if self._building_table:
            return
        index = self._recipient_index(item.row())
        if index is None:
            return
        if item.column() == 0:
            key = recipient_phone_key(self.recipients[index])
            selected_keys = self.selected_phone_keys()
            if item.checkState() == Qt.Checked:
                selected_keys.add(key)
            else:
                selected_keys.discard(key)
        elif item.column() == 1:
            old_key = recipient_phone_key(self.recipients[index])
            phone = item.text().strip()
            normalized, status = normalize_us_phone(phone)
            if status == "Valid":
                key = normalized
                duplicate = any(
                    other_index != index and recipient_phone_key(recipient) == key
                    for other_index, recipient in enumerate(self.recipients)
                )
                if duplicate:
                    QMessageBox.warning(self, "Edit recipient", "That phone number already exists.")
                    self.refresh_table()
                    return
                self.recipients[index]["phone"] = normalized
            else:
                self.recipients[index]["phone"] = phone
            self.replace_selected_phone_key(old_key, recipient_phone_key(self.recipients[index]))
            self.refresh_table()
        elif item.column() == 3:
            self.recipients[index]["notes"] = item.text().strip()
        self.save_and_update()

    def _recipient_index(self, visible_row: int) -> int | None:
        header = self.table.verticalHeaderItem(visible_row)
        if header is None:
            return None
        return int(header.text())

    def selected_visible_index(self) -> int | None:
        row = self.table.currentRow()
        if row < 0:
            return None
        return self._recipient_index(row)

    def checked_recipient_indexes(self) -> list[int]:
        scope = self.current_group_scope()
        selected_keys = self.selected_phone_keys()
        return [
            index
            for index, recipient in enumerate(self.recipients)
            if recipient_phone_key(recipient) in selected_keys
            and (scope == ALL_RECIPIENTS or set(scope).intersection(valid_recipient_groups(recipient, self.groups)))
        ]

    def show_recipient_context_menu(self, position) -> None:
        row = self.table.rowAt(position.y())
        if row < 0:
            return
        self.table.selectRow(row)
        menu = QMenu(self.table)
        menu.addAction("Edit", self.edit_selected)
        menu.addAction("Delete...", self.delete_highlighted_recipient)
        menu.exec(self.table.viewport().mapToGlobal(position))

    def add_person(self) -> None:
        dialog = PersonDialog(
            self, groups=self.groups, selected_group=self.preferred_group(), group_labels=self.group_labels()
        )
        if dialog.exec() != PersonDialog.Accepted:
            return
        phone, groups, notes = dialog.values()
        normalized, status = normalize_us_phone(phone)
        if status != "Valid":
            QMessageBox.warning(self, "Add recipient", status)
            return
        valid_groups = self.valid_groups(groups)
        existing_index = find_recipient_index_by_phone(self.recipients, normalized)
        if existing_index is not None:
            existing = self.recipients[existing_index]
            new_groups = [group for group in valid_groups if group not in valid_recipient_groups(existing, self.groups)]
            if not new_groups:
                QMessageBox.information(self, "Add recipient", "That phone number already exists in the selected group.")
                return
            existing["groups"] = [*valid_recipient_groups(existing, self.groups), *new_groups]
            existing["group"] = existing["groups"][0]
            if notes:
                existing["notes"] = "\n".join(text for text in [existing.get("notes", ""), notes] if text)
            self.recent_group = new_groups[0]
            self.save_and_update(selected_group=new_groups[0])
            return
        self.recipients.append({"phone": normalized, "selected": False, "group": valid_groups[0], "groups": valid_groups, "notes": notes})
        self.recent_group = valid_groups[0]
        self.save_and_update(selected_group=valid_groups[0])

    def paste_list(self) -> None:
        dialog = PasteListDialog(
            self,
            self.existing_group_memberships(),
            self.groups,
            self.select_recipient_by_normalized_phone,
            preferred_group=self.preferred_group(),
            group_labels=self.group_labels(),
        )
        if dialog.exec() != PasteListDialog.Accepted:
            return
        group = self.valid_group(dialog.selected_group())
        actions = self.add_import_rows(dialog.rows_to_add(), group)
        added, added_to_group, duplicates, existing, invalid = dialog.summary_counts()
        self.show_import_result("Paste list", added, added_to_group, duplicates, existing, invalid, dialog.invalid_examples())
        if actions:
            self.last_imported_numbers = actions

    def existing_normalized_numbers(self) -> set[str]:
        numbers: set[str] = set()
        for recipient in self.recipients:
            normalized, status = normalize_us_phone(recipient.get("phone", ""))
            if status == "Valid":
                numbers.add(normalized)
        return numbers

    def existing_group_memberships(self) -> dict[str, list[str]]:
        memberships: dict[str, list[str]] = {}
        for recipient in self.recipients:
            normalized, status = normalize_us_phone(recipient.get("phone", ""))
            if status == "Valid":
                memberships[normalized] = valid_recipient_groups(recipient, self.groups)
        return memberships

    def import_csv(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Import File",
            "",
            "Import files (*.txt *.csv *.xlsx);;Text files (*.txt);;CSV files (*.csv);;Excel files (*.xlsx);;All files (*)",
        )
        if not path:
            return
        self.import_file_path(path)

    def import_file_path(self, path: str) -> None:
        try:
            preview_rows = preview_import_file(path, self.existing_group_memberships(), self.preferred_group())
        except (OSError, ValueError) as exc:
            QMessageBox.critical(self, "Import file", f"The file could not be imported: {exc}")
            return
        dialog = ImportPreviewDialog(
            self,
            preview_rows,
            self.groups,
            self.preferred_group(),
            self.select_recipient_by_normalized_phone,
            lambda group: preview_import_file(path, self.existing_group_memberships(), self.valid_group(group)),
            group_labels=self.group_labels(),
        )
        if dialog.exec() != ImportPreviewDialog.Accepted:
            return
        group = self.valid_group(dialog.selected_group())
        preview_rows = dialog.preview_rows
        actions = self.add_import_rows(preview_rows, group)
        summary = preview_summary(preview_rows)
        if not actions:
            QMessageBox.warning(self, "Import file", "No new valid phone numbers were found in the file.")
        self.show_import_result(
            "Import file",
            summary.added,
            summary.added_to_group,
            summary.duplicates,
            summary.already_exists,
            summary.invalid,
            dialog.invalid_examples(),
        )
        if actions:
            self.last_imported_numbers = actions

    def dragEnterEvent(self, event) -> None:
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event) -> None:
        for url in event.mimeData().urls():
            path = url.toLocalFile()
            if path:
                self.import_file_path(path)
                event.acceptProposedAction()
                return

    def add_import_rows(self, preview_rows, group: str) -> list[str | dict]:
        actions = apply_import_rows(self.recipients, preview_rows, group)
        if actions:
            self.recent_group = group
            self.save_and_update(selected_group=group)
        return actions

    def show_import_result(
        self,
        title: str,
        added: int,
        added_to_group: int,
        duplicates: int,
        existing: int,
        invalid: int,
        invalid_examples: list[str],
    ) -> None:
        extracted = added + added_to_group + duplicates + existing + invalid
        invalid_text = ""
        if invalid_examples:
            invalid_text = "\nInvalid examples:\n" + "\n".join(invalid_examples)
        QMessageBox.information(
            self,
            title,
            f"Extracted: {extracted}\n"
            f"New Recipients: {added}\n"
            f"Added to Group: {added_to_group}\n"
            f"Already in Group: {existing}\n"
            f"Duplicates in Input: {duplicates}\n"
            f"Invalid: {invalid}"
            f"{invalid_text}",
        )

    def undo_last_import(self) -> None:
        if not self.last_imported_numbers:
            QMessageBox.information(self, "Undo last import", "There is no import to undo.")
            return
        removed = remove_imported_numbers(self.recipients, self.last_imported_numbers)
        self.last_imported_numbers = []
        self.save_and_update()
        QMessageBox.information(self, "Undo last import", f"Undid {removed} change(s) from the last import.")

    def select_recipient_by_normalized_phone(self, normalized: str) -> None:
        index = find_recipient_index_by_phone(self.recipients, normalized)
        if index is None:
            return
        self.refresh_group_list(ALL_RECIPIENTS)
        self.search.clear()
        self.refresh_table()
        for row in range(self.table.rowCount()):
            if self._recipient_index(row) == index:
                self.table.selectRow(row)
                self.table.scrollToItem(self.table.item(row, 1))
                return

    def edit_selected(self) -> None:
        index = self.selected_visible_index()
        if index is None:
            QMessageBox.information(self, "Edit person", "Select one person to edit.")
            return
        recipient = self.recipients[index]
        dialog = PersonDialog(
            self,
            recipient.get("phone", ""),
            self.groups,
            valid_recipient_groups(recipient, self.groups),
            recipient.get("notes", ""),
            group_labels=self.group_labels(),
        )
        if dialog.exec() != PersonDialog.Accepted:
            return
        phone, groups, notes = dialog.values()
        normalized, status = normalize_us_phone(phone)
        if status != "Valid":
            QMessageBox.warning(self, "Edit recipient", status)
            return
        if any(other_index != index and recipient_phone_key(other) == normalized for other_index, other in enumerate(self.recipients)):
            QMessageBox.warning(self, "Edit recipient", "That phone number already exists.")
            return
        valid_groups = self.valid_groups(groups)
        old_key = recipient_phone_key(recipient)
        recipient["phone"] = normalized
        recipient["group"] = valid_groups[0]
        recipient["groups"] = valid_groups
        recipient["notes"] = notes
        self.replace_selected_phone_key(old_key, recipient_phone_key(recipient))
        self.recent_group = valid_groups[0]
        self.save_and_update(selected_group=valid_groups[0])

    def batch_edit_checked(self) -> None:
        indexes = self.checked_recipient_indexes()
        if not indexes:
            QMessageBox.information(self, "Batch edit", NO_CHECKED_RECIPIENTS_MESSAGE)
            return
        dialog = BatchEditDialog(self, self.groups, group_labels=self.group_labels())
        if dialog.exec() != BatchEditDialog.Accepted:
            return
        group, notes = dialog.values()
        if group is None and notes is None:
            QMessageBox.information(self, "Batch edit", "Choose a group or notes change.")
            return
        updated = batch_update_recipients(self.recipients, indexes, group=group, notes=notes)
        if group:
            self.recent_group = group
        self.save_and_update(selected_group=self.current_group_filter())
        QMessageBox.information(self, "Batch edit", f"Updated {updated} recipients.")

    def delete_selected(self) -> None:
        indexes = self.checked_recipient_indexes()
        if not indexes:
            QMessageBox.information(self, "Delete recipient", NO_CHECKED_RECIPIENTS_MESSAGE)
            return
        group = self.current_group_filter()
        dialog = DeleteConfirmationDialog(len(indexes), self, group_name=workspace_title(group_display_path(self.group_tree, group)))
        if dialog.exec() != DeleteConfirmationDialog.Accepted:
            return
        deleted_keys = {recipient_phone_key(self.recipients[index]) for index in indexes}
        for index in sorted(indexes, reverse=True):
            del self.recipients[index]
        self.discard_selected_phone_keys(deleted_keys)
        self.save_and_update(selected_group=group)

    def delete_highlighted_recipient(self) -> None:
        index = self.selected_visible_index()
        if index is None:
            QMessageBox.information(self, "Delete recipient", "Select one recipient to delete.")
            return
        self.delete_recipient_at_index(index)

    def delete_recipient_at_index(self, index: int) -> None:
        if not 0 <= index < len(self.recipients):
            return
        phone = str(self.recipients[index].get("phone", ""))
        display_phone = format_phone_number(phone, self.current_phone_format())
        answer = QMessageBox.question(
            self,
            "Delete this recipient?",
            f"Delete recipient {display_phone}?\n\nThis cannot be undone.",
        )
        if answer != QMessageBox.Yes:
            return
        deleted_key = recipient_phone_key(self.recipients[index])
        del self.recipients[index]
        self.discard_selected_phone_keys({deleted_key})
        self.save_and_update(selected_group=self.current_group_filter())

    def set_all_visible(self, selected: bool) -> None:
        selected_keys = self.selected_phone_keys()
        visible_keys = {recipient_phone_key(self.recipients[index]) for index in self.visible_indexes()}
        if selected:
            selected_keys.update(visible_keys)
        else:
            selected_keys.difference_update(visible_keys)
        self.save_and_update()

    def visible_indexes(self) -> list[int]:
        return [
            index
            for row in range(self.table.rowCount())
            for index in [self._recipient_index(row)]
            if index is not None
        ]

    def scope_selection(self, scope: str):
        return resolve_recipient_scope(
            self.recipients,
            scope,
            group_filter=self.current_group_scope(),
            query=self.search.text(),
            phone_format=self.current_phone_format(),
            sort_field=self.sort_field_combo.currentData(),
            descending=self.sort_direction_combo.currentData(),
        )

    def scope_counts(self) -> dict[str, int]:
        return {
            SCOPE_ALL: len(self.scope_selection(SCOPE_ALL).recipients),
            SCOPE_GROUP: len(self.scope_selection(SCOPE_GROUP).recipients),
            SCOPE_SEARCH: len(self.scope_selection(SCOPE_SEARCH).recipients),
            SCOPE_SELECTION: len(self.scope_selection(SCOPE_SELECTION).recipients),
        }

    def create_group(self, parent_id: str | None = None) -> None:
        title = "New subgroup" if parent_id else "New group"
        dialog = GroupNameDialog(
            self, title=title, validator=lambda value: group_name_error(value, self.groups)
        )
        if dialog.exec() != GroupNameDialog.Accepted:
            return
        name = dialog.group_name()
        if not create_group(self.groups, name):
            QMessageBox.warning(self, title, group_name_error(name, self.groups) or "The group could not be created.")
            return
        record = add_group_record(self.group_tree, name.strip(), parent_id)
        if record is None:
            self.groups.remove(name.strip())
            QMessageBox.warning(self, title, "That group cannot be created at this level.")
            return
        self.persist_group_colors()
        self.save_and_update(selected_group=name.strip())

    def create_subgroup(self) -> None:
        record = record_by_id(self.group_tree, self.current_group_id())
        if record is None or record["name"] == DEFAULT_GROUP:
            QMessageBox.information(self, "New subgroup", "Select a user-created group first.")
            return
        parent_id = record.get("parent_id") or record["id"]
        self.create_group(parent_id)

    def rename_group(self) -> None:
        group = self.current_named_group()
        if group is None or group == DEFAULT_GROUP:
            QMessageBox.information(self, "Rename group", "Select a user-created group to rename.")
            return
        dialog = GroupNameDialog(
            self,
            title="Rename group",
            initial_name=group,
            validator=lambda value: group_name_error(value, self.groups, exclude=group),
        )
        if dialog.exec() != GroupNameDialog.Accepted:
            return
        name = dialog.group_name()
        if not rename_group(self.recipients, self.groups, group, name):
            QMessageBox.warning(
                self,
                "Rename group",
                group_name_error(name, self.groups, exclude=group) or "The group could not be renamed.",
            )
            return
        renamed = name.strip()
        record = record_by_id(self.group_tree, self.current_group_id())
        if record:
            record["name"] = renamed
        rename_group_color(self.group_colors, group, renamed)
        if group in self.group_selections:
            self.group_selections[renamed] = self.group_selections.pop(group)
        self.save_and_update(selected_group=renamed)

    def change_group_color(self, target_group: str | None = None) -> None:
        active_group = self.current_group_filter()
        group = target_group or self.current_named_group()
        if group in {None, ALL_RECIPIENTS, DEFAULT_GROUP} or group not in self.groups:
            return
        dialog = GroupColorDialog(self, self.group_color(group))
        if dialog.exec() != GroupColorDialog.Accepted:
            return
        color = dialog.selected_color()
        if color not in GROUP_COLOR_PALETTE:
            return
        record = record_by_name(self.group_tree, group)
        if record:
            record["color"] = color
        self.group_colors[group] = color
        self.persist_group_colors()
        error = save_recipient_data(self.recipients, self.groups, self.settings)
        self.refresh_group_list(active_group)
        if error:
            QMessageBox.warning(self, "Group color", error)

    def delete_group(self) -> None:
        group = self.current_named_group()
        if group is None or group == DEFAULT_GROUP:
            QMessageBox.information(self, "Delete group", "Select a user-created group to delete.")
            return
        record = record_by_id(self.group_tree, self.current_group_id())
        children = children_of(self.group_tree, record["id"]) if record else []
        promote_children = False
        if children:
            dialog = QMessageBox(self)
            dialog.setWindowTitle("Delete group")
            dialog.setText(f"Delete group '{group}'? Recipients will not be deleted.")
            promote = dialog.addButton("Delete Group and Move Subgroups to Top Level", QMessageBox.AcceptRole)
            cascade = dialog.addButton("Delete Group and Its Subgroups", QMessageBox.DestructiveRole)
            dialog.addButton(QMessageBox.Cancel)
            dialog.exec()
            if dialog.clickedButton() is promote:
                promote_children = True
                removed_names = [group]
            elif dialog.clickedButton() is cascade:
                removed_names = [group, *(child["name"] for child in children)]
            else:
                return
        else:
            answer = QMessageBox.question(self, "Delete group", f"Delete group '{group}'? Recipients will not be deleted.")
            if answer != QMessageBox.Yes:
                return
            removed_names = [group]
        if record:
            remove_group_records(self.group_tree, record["id"], promote_children)
        for removed_name in removed_names:
            delete_group(self.recipients, self.groups, removed_name)
            delete_group_color(self.group_colors, removed_name)
            self.group_selections.pop(removed_name, None)
        self.persist_group_colors()
        self.save_and_update(selected_group=ALL_RECIPIENTS)

    def move_group(self, to_top_level: bool = False) -> None:
        record = record_by_id(self.group_tree, self.current_group_id())
        if record is None or record["name"] == DEFAULT_GROUP:
            return
        if to_top_level:
            if not move_group_record(self.group_tree, record["id"], None):
                return
        else:
            candidates = [
                item for item in self.group_tree
                if item["id"] != record["id"] and item["name"] != DEFAULT_GROUP and item.get("parent_id") is None
            ]
            if not candidates:
                QMessageBox.information(self, "Move group", "No eligible top-level group is available.")
                return
            names = [item["name"] for item in candidates]
            name, ok = QInputDialog.getItem(self, "Move group", "Parent group", names, 0, False)
            if not ok:
                return
            parent = next(item for item in candidates if item["name"] == name)
            if not move_group_record(self.group_tree, record["id"], parent["id"]):
                QMessageBox.warning(self, "Move group", "A group with subgroups cannot become a subgroup.")
                return
        self.persist_group_colors()
        self.save_and_update(selected_group=record["name"])

    def show_group_context_menu(self, position) -> None:
        item = self.group_list.itemAt(position)
        if item is None:
            return
        record = record_by_id(self.group_tree, item.data(Qt.UserRole + 1))
        if record is None or record["name"] == DEFAULT_GROUP:
            return
        menu = QMenu(self)
        if record.get("parent_id") is None:
            menu.addAction("Add Subgroup", lambda: self.run_group_action(record["id"], self.create_subgroup))
        menu.addAction("Rename", lambda: self.run_group_action(record["id"], self.rename_group))
        menu.addAction("Change Color", lambda: self.change_group_color(record["name"]))
        if record.get("parent_id") is None:
            menu.addAction("Move", lambda: self.run_group_action(record["id"], self.move_group))
        else:
            menu.addAction("Move to Another Group", lambda: self.run_group_action(record["id"], self.move_group))
            menu.addAction("Move to Top Level", lambda: self.run_group_action(record["id"], lambda: self.move_group(True)))
        menu.addSeparator()
        menu.addAction("Delete", lambda: self.run_group_action(record["id"], self.delete_group))
        menu.exec(self.group_list.viewport().mapToGlobal(position))

    def run_group_action(self, group_id: str, callback) -> None:
        self.select_group_id(group_id)
        callback()

    def assign_checked_to_group(self) -> None:
        indexes = self.checked_recipient_indexes()
        if not indexes:
            QMessageBox.information(self, "Add to group", NO_CHECKED_RECIPIENTS_MESSAGE)
            return
        if not self.groups:
            QMessageBox.information(self, "Add to group", "Create a group first.")
            return
        labels = self.group_labels()
        label, ok = QInputDialog.getItem(self, "Add to group", "Group", list(labels.values()), 0, False)
        if not ok:
            return
        group = next(name for name in self.groups if labels[name] == label)
        assign_to_group(self.recipients, indexes, group)
        self.recent_group = group
        self.save_and_update(selected_group=self.current_group_filter())

    def remove_checked_from_current_group(self) -> None:
        indexes = self.checked_recipient_indexes()
        if not indexes:
            QMessageBox.information(self, "Remove from group", NO_CHECKED_RECIPIENTS_MESSAGE)
            return
        group = self.current_named_group()
        if group is None:
            QMessageBox.information(self, "Remove from group", "Open a group before removing checked recipients from it.")
            return
        remove_from_group(self.recipients, indexes, group)
        self.selected_phone_keys(group).difference_update(
            recipient_phone_key(self.recipients[index]) for index in indexes
        )
        self.save_and_update(selected_group=group)

    def restore_view_settings(self) -> None:
        for combo, key in (
            (self.copy_scope_combo, "copy_scope"), (self.copy_format_combo, "copy_format"),
            (self.sort_field_combo, "sort_field"), (self.sort_direction_combo, "sort_descending"),
        ):
            combo.blockSignals(True)
            combo.setCurrentIndex(max(0, combo.findData(self.settings.get(key, ""))))
            combo.blockSignals(False)

    def view_settings_changed(self) -> None:
        self.settings["copy_scope"] = self.copy_scope_combo.currentData()
        self.settings["copy_format"] = self.copy_format_combo.currentData()
        self.settings["sort_field"] = self.sort_field_combo.currentData()
        self.settings["sort_descending"] = self.sort_direction_combo.currentData()
        self.refresh_table()
        error = save_recipient_data(self.recipients, self.groups, self.settings)
        if error:
            QMessageBox.warning(self, "Local data", error)

    def copy_preview(self, scope: str) -> tuple[str, str]:
        visible = self.visible_indexes()
        selected = self.selected_phone_keys()
        checked = [i for i in visible if recipient_phone_key(self.recipients[i]) in selected]
        checked_only = scope == SCOPE_SELECTION or (scope == "auto" and bool(checked))
        recipients = [self.recipients[i] for i in (checked if checked_only else visible)]
        output = build_copy_text(recipients, self.copy_format_combo.currentData(), self.current_phone_format())
        label = "Copy" if checked_only else "Copy All"
        return f"{label} ({len(output.splitlines())})", output

    def update_copy_button(self) -> None:
        self.copy_feedback.stop()
        label, output = self.copy_preview(self.copy_scope_combo.currentData())
        self.bulk_copy_button.setStyleSheet("")
        self.bulk_copy_button.setText(label)
        self.bulk_copy_button.setEnabled(bool(output))

    def copy_selected(self) -> None:
        self.copy_recipients(self.copy_scope_combo.currentData())

    def copy_checked_recipients(self) -> None:
        self.copy_recipients(SCOPE_SELECTION)

    def copy_recipients(self, scope: str) -> None:
        _, output = self.copy_preview(scope)
        if not output:
            QMessageBox.information(self, "Copy", "No valid numbers to copy.")
            return
        try:
            QApplication.clipboard().setText(output)
        except RuntimeError as exc:
            QMessageBox.critical(self, "Copy", f"The numbers could not be copied: {exc}")
            return
        self.bulk_copy_button.setText("✓ Copied")
        self.bulk_copy_button.setStyleSheet("QPushButton { background-color: #157347; color: white; }")
        self.copy_feedback.start(1300)

    def export_recipients(self) -> None:
        dialog = ExportDialog(self, self.scope_counts())
        if dialog.exec() != ExportDialog.Accepted:
            return
        file_format, scope = dialog.values()
        selection = self.scope_selection(scope)
        if not selection.recipients:
            QMessageBox.information(self, "Export", selection.empty_reason)
            return

        extensions = {"txt": "txt", "csv": "csv", "xlsx": "xlsx"}
        filters = {
            "txt": "Text files (*.txt)",
            "csv": "CSV files (*.csv)",
            "xlsx": "Excel files (*.xlsx)",
        }
        default_name = f"recipients.{extensions[file_format]}"
        path, _ = QFileDialog.getSaveFileName(self, "Export", default_name, filters[file_format])
        if not path:
            return
        if "." not in path.rsplit("/", 1)[-1]:
            path = f"{path}.{extensions[file_format]}"
        try:
            if file_format == "txt":
                with open(path, "w", encoding="utf-8") as handle:
                    handle.write(export_txt(selection.recipients, self.current_phone_format()))
            elif file_format == "csv":
                with open(path, "w", encoding="utf-8", newline="") as handle:
                    handle.write(export_csv(selection.recipients, self.current_phone_format()))
            else:
                with open(path, "wb") as handle:
                    handle.write(export_xlsx_bytes(selection.recipients, self.current_phone_format()))
        except OSError as exc:
            QMessageBox.critical(self, "Export", f"Could not export recipients: {exc}")
            return
        QMessageBox.information(self, "Export", "Recipients exported.")

    def export_backup(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, "Export Backup", "recipients-backup.json", "JSON files (*.json)")
        if not path:
            return
        try:
            with open(path, "w", encoding="utf-8") as handle:
                handle.write(backup_json(self.recipients, self.groups, self.settings))
        except OSError as exc:
            QMessageBox.critical(self, "Export backup", f"Could not export backup: {exc}")
            return
        QMessageBox.information(self, "Export backup", "Backup exported.")

    def import_backup(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Import Backup", "", "JSON files (*.json);;All files (*)")
        if not path:
            return
        try:
            with open(path, "r", encoding="utf-8") as handle:
                recipients, groups, settings, version = parse_backup_json(handle.read())
        except (OSError, ValueError) as exc:
            QMessageBox.critical(self, "Import backup", f"Backup could not be imported: {exc}")
            return
        answer = QMessageBox.question(
            self,
            "Import backup",
            f"Replace existing PourSend data with this backup?\n\n"
            f"Recipients: {len(recipients)}\nGroups: {len(groups)}\nBackup version: {version}",
        )
        if answer != QMessageBox.Yes:
            return
        prepare_poursend_groups(groups, settings)
        migration_warnings = settings.pop("migration_warnings", [])
        error = save_recipient_data(recipients, groups, settings)
        if error:
            QMessageBox.critical(self, "Import backup", error)
            return
        self.recipients = recipients
        self.groups = groups
        self.settings = settings
        self.recent_group = DEFAULT_GROUP
        self.group_tree = normalize_group_tree(self.groups, self.settings.get("group_tree"), self.settings.get("group_colors"))
        self.group_selections = self.load_group_selections()
        self.group_colors = ensure_group_colors(self.groups, self.settings.get("group_colors"))
        self.last_imported_numbers = []
        self.set_phone_format(self.settings.get("phone_format"))
        self.restore_view_settings()
        self.sync_current_selection_flags(ALL_RECIPIENTS)
        self.refresh_group_list(ALL_RECIPIENTS)
        self.refresh_table()
        if migration_warnings:
            QMessageBox.warning(self, "Import backup", "\n".join(migration_warnings))
        QMessageBox.information(self, "Import backup", "Backup imported.")

    def clear_all(self) -> None:
        answer = QMessageBox.question(self, "Clear all data", "Clear all saved recipients?")
        if answer != QMessageBox.Yes:
            return
        self.recipients.clear()
        self.groups.clear()
        self.group_tree.clear()
        self.group_selections.clear()
        self.group_colors.clear()
        self.save_and_update(selected_group=ALL_RECIPIENTS)

    def show_about(self) -> None:
        dialog = QMessageBox(self)
        dialog.setWindowTitle("About PourSend")
        dialog.setIconPixmap(logo_pixmap(128))
        dialog.setText("PourSend")
        dialog.setInformativeText(
            f"Version {__version__}\n\n"
            "A local desktop utility for organizing recipients and preparing phone-number lists."
        )
        dialog.setStandardButtons(QMessageBox.Ok)
        dialog.exec()

    def save_and_update(self, selected_group: str | None = None) -> None:
        self.groups = collect_groups(self.recipients, self.groups)
        if self.recent_group not in self.groups:
            self.recent_group = DEFAULT_GROUP
        self.persist_group_selections()
        self.persist_group_colors()
        self.sync_current_selection_flags(selected_group)
        error = save_recipient_data(self.recipients, self.groups, self.settings)
        self.refresh_group_list(selected_group)
        self.refresh_table()
        if error:
            QMessageBox.warning(self, "Local data", error)

    def update_counts(self) -> None:
        current_group = self.current_group_filter()
        group_count = self.table.rowCount()
        group_label = workspace_title(group_display_path(self.group_tree, current_group))
        self.workspace_title.setText(group_label)
        self.workspace_meta.setText("1 recipient" if group_count == 1 else f"{group_count} recipients")
        self.update_recipient_action_states()

    def valid_group(self, group: str) -> str:
        return valid_group_or_default(group, self.groups)

    def valid_groups(self, groups: list[str]) -> list[str]:
        valid = []
        for group in groups:
            clean = self.valid_group(group)
            if clean not in valid:
                valid.append(clean)
        return valid or [DEFAULT_GROUP]

    def current_phone_format(self) -> str:
        return self.phone_format_combo.currentData()

    def set_phone_format(self, format_key: str | None) -> None:
        for index in range(self.phone_format_combo.count()):
            if self.phone_format_combo.itemData(index) == format_key:
                self.phone_format_combo.blockSignals(True)
                self.phone_format_combo.setCurrentIndex(index)
                self.phone_format_combo.blockSignals(False)
                return

    def phone_format_changed(self) -> None:
        self.settings["phone_format"] = self.current_phone_format()
        self.save_and_update(selected_group=self.current_group_filter())


def main() -> int:
    QGuiApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    app = QApplication(sys.argv)
    app.setWindowIcon(QIcon(str(resource_path(APP_ICON_ASSET))))
    window = MainWindow()
    window.show()
    return app.exec()


def editable_text_widget_has_focus(widget=None) -> bool:
    focused = widget if widget is not None else QApplication.focusWidget()
    if focused is None:
        return False
    if isinstance(focused, QLineEdit):
        return not focused.isReadOnly()
    if isinstance(focused, (QTextEdit, QPlainTextEdit)):
        return not focused.isReadOnly()
    return False


if __name__ == "__main__":
    raise SystemExit(main())
