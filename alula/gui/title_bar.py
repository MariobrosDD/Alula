from enum import Enum

from PySide6.QtCore import QPointF, QRect, Qt
from PySide6.QtGui import QColor, QMouseEvent, QPainter, QPaintEvent, QPen, QResizeEvent
from PySide6.QtWidgets import QHBoxLayout, QLabel, QMenuBar, QPushButton, QWidget

from alula.gui.theme import BLACK, PRIMARY_TEXT

TITLE_BAR_HEIGHT = 40
WINDOW_BUTTON_WIDTH = 46
GLYPH_SIZE = 10
RESIZE_MARGIN = 5
CORNER_SIZE = 10


class WindowAction(Enum):
    MINIMIZE = "Minimize"
    MAXIMIZE = "Maximize"
    RESTORE = "Restore"
    CLOSE = "Close"


def draw_glyph(painter: QPainter, action: WindowAction, glyph: QRect) -> None:
    left, top = glyph.left(), glyph.top()
    right, bottom = left + GLYPH_SIZE, top + GLYPH_SIZE
    middle = top + GLYPH_SIZE // 2
    if action is WindowAction.MINIMIZE:
        painter.drawLine(left, middle, right, middle)
    elif action is WindowAction.MAXIMIZE:
        painter.drawRect(left, top, GLYPH_SIZE - 1, GLYPH_SIZE - 1)
    elif action is WindowAction.RESTORE:
        painter.drawRect(left, top + 2, GLYPH_SIZE - 3, GLYPH_SIZE - 3)
        painter.drawLine(left + 2, top + 2, left + 2, top)
        painter.drawLine(left + 2, top, right - 1, top)
        painter.drawLine(right - 1, top, right - 1, bottom - 3)
        painter.drawLine(right - 1, bottom - 3, right - 3, bottom - 3)
    else:
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.drawLine(QPointF(left, top), QPointF(right, bottom))
        painter.drawLine(QPointF(right, top), QPointF(left, bottom))


class WindowButton(QPushButton):
    def __init__(self, action: WindowAction, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("CloseButton" if action is WindowAction.CLOSE else "WindowButton")
        self.setFixedSize(WINDOW_BUTTON_WIDTH, TITLE_BAR_HEIGHT)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.set_action(action)

    def set_action(self, action: WindowAction) -> None:
        self.action = action
        self.setToolTip(action.value)
        self.update()

    def glyph_colour(self) -> QColor:
        inverted = self.action is WindowAction.CLOSE and self.underMouse()
        return QColor(BLACK if inverted else PRIMARY_TEXT)

    def paintEvent(self, event: QPaintEvent) -> None:
        super().paintEvent(event)
        painter = QPainter(self)
        pen = QPen(self.glyph_colour(), 1)
        pen.setCosmetic(True)
        painter.setPen(pen)
        glyph = QRect(
            (self.width() - GLYPH_SIZE) // 2,
            (self.height() - GLYPH_SIZE) // 2,
            GLYPH_SIZE,
            GLYPH_SIZE,
        )
        draw_glyph(painter, self.action, glyph)
        painter.end()


class TitleBar(QWidget):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("TitleBar")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setFixedHeight(TITLE_BAR_HEIGHT)
        self.drag_pending = False

        self.title = QLabel(self)
        self.title.setObjectName("WindowTitle")
        self.title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.title.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)

        self.menu_bar = QMenuBar()
        self.menu_bar.setNativeMenuBar(False)
        self.minimize_button = WindowButton(WindowAction.MINIMIZE)
        self.maximize_button = WindowButton(WindowAction.MAXIMIZE)
        self.close_button = WindowButton(WindowAction.CLOSE)
        self.minimize_button.clicked.connect(lambda: self.window().showMinimized())
        self.maximize_button.clicked.connect(self.toggle_maximized)
        self.close_button.clicked.connect(lambda: self.window().close())

        layout = QHBoxLayout(self)
        layout.setContentsMargins(16, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self.menu_bar, alignment=Qt.AlignmentFlag.AlignVCenter)
        layout.addStretch(1)
        layout.addWidget(self.minimize_button)
        layout.addWidget(self.maximize_button)
        layout.addWidget(self.close_button)

    def set_title(self, text: str) -> None:
        self.title.setText(text.upper())

    def toggle_maximized(self) -> None:
        window = self.window()
        if window.isMaximized():
            window.showNormal()
        else:
            window.showMaximized()

    def sync_window_state(self, maximized: bool) -> None:
        self.maximize_button.set_action(WindowAction.RESTORE if maximized else WindowAction.MAXIMIZE)

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        self.title.setGeometry(0, 0, self.width(), self.height())
        self.title.lower()

    def mousePressEvent(self, event: QMouseEvent) -> None:
        self.drag_pending = event.button() is Qt.MouseButton.LeftButton

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self.drag_pending and event.buttons() & Qt.MouseButton.LeftButton:
            self.drag_pending = False
            handle = self.window().windowHandle()
            if handle is not None:
                handle.startSystemMove()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        self.drag_pending = False

    def mouseDoubleClickEvent(self, event: QMouseEvent) -> None:
        if event.button() is Qt.MouseButton.LeftButton:
            self.drag_pending = False
            self.toggle_maximized()


GRIP_EDGES = (
    Qt.Edge.LeftEdge,
    Qt.Edge.RightEdge,
    Qt.Edge.TopEdge,
    Qt.Edge.BottomEdge,
    Qt.Edge.TopEdge | Qt.Edge.LeftEdge,
    Qt.Edge.TopEdge | Qt.Edge.RightEdge,
    Qt.Edge.BottomEdge | Qt.Edge.LeftEdge,
    Qt.Edge.BottomEdge | Qt.Edge.RightEdge,
)


def is_corner(edges: Qt.Edge) -> bool:
    horizontal = bool(edges & (Qt.Edge.LeftEdge | Qt.Edge.RightEdge))
    vertical = bool(edges & (Qt.Edge.TopEdge | Qt.Edge.BottomEdge))
    return horizontal and vertical


def resize_cursor(edges: Qt.Edge) -> Qt.CursorShape:
    if is_corner(edges):
        falling_diagonal = edges in (
            Qt.Edge.TopEdge | Qt.Edge.LeftEdge,
            Qt.Edge.BottomEdge | Qt.Edge.RightEdge,
        )
        return Qt.CursorShape.SizeFDiagCursor if falling_diagonal else Qt.CursorShape.SizeBDiagCursor
    if edges & (Qt.Edge.LeftEdge | Qt.Edge.RightEdge):
        return Qt.CursorShape.SizeHorCursor
    return Qt.CursorShape.SizeVerCursor


def _axis_span(at_start: bool, at_end: bool, length: int, thickness: int) -> tuple[int, int]:
    if at_start:
        return 0, thickness
    if at_end:
        return length - thickness, thickness
    return CORNER_SIZE, length - 2 * CORNER_SIZE


def grip_geometry(edges: Qt.Edge, width: int, height: int) -> QRect:
    thickness = CORNER_SIZE if is_corner(edges) else RESIZE_MARGIN
    x, grip_width = _axis_span(
        bool(edges & Qt.Edge.LeftEdge), bool(edges & Qt.Edge.RightEdge), width, thickness
    )
    y, grip_height = _axis_span(
        bool(edges & Qt.Edge.TopEdge), bool(edges & Qt.Edge.BottomEdge), height, thickness
    )
    return QRect(x, y, grip_width, grip_height)


class ResizeGrip(QWidget):
    def __init__(self, edges: Qt.Edge, parent: QWidget) -> None:
        super().__init__(parent)
        self.edges = edges
        self.setCursor(resize_cursor(edges))
        self.show()

    def place(self, width: int, height: int) -> None:
        self.setGeometry(grip_geometry(self.edges, width, height))
        self.raise_()

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() is Qt.MouseButton.LeftButton:
            handle = self.window().windowHandle()
            if handle is not None:
                handle.startSystemResize(self.edges)


def create_resize_grips(window: QWidget) -> list[ResizeGrip]:
    return [ResizeGrip(edges, window) for edges in GRIP_EDGES]
