from collections.abc import Sequence

from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.figure import Figure
from PySide6.QtCore import QLocale, Qt, Signal
from PySide6.QtGui import QWheelEvent
from PySide6.QtWidgets import (
    QDoubleSpinBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from alula.gui.aircraft_summary import KeyFigure
from alula.gui.widgets import StatTile

NO_AIRCRAFT_NOTICE = "Load an aircraft on the Aircraft page first."
SECTION_GAP = 40


class BasePage(QWidget):
    def __init__(self, title: str, subtitle: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("Page")
        self.title = QLabel(title)
        self.title.setObjectName("PageTitle")
        self.subtitle = QLabel(subtitle)
        self.subtitle.setObjectName("Path")
        heading = QVBoxLayout()
        heading.setSpacing(6)
        heading.addWidget(self.title)
        heading.addWidget(self.subtitle)
        self.header_actions = QHBoxLayout()
        self.header_actions.setSpacing(12)
        header = QHBoxLayout()
        header.addLayout(heading, stretch=1)
        header.addLayout(self.header_actions)

        self.notice = QLabel(NO_AIRCRAFT_NOTICE)
        self.notice.setObjectName("Notice")

        content = QWidget()
        content.setObjectName("PageContent")
        self.content = QVBoxLayout(content)
        self.content.setContentsMargins(0, 0, 24, 40)
        self.content.setSpacing(SECTION_GAP)
        self.content.addWidget(self.notice)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(content)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(48, 40, 24, 0)
        layout.setSpacing(32)
        layout.addLayout(header)
        layout.addWidget(scroll, stretch=1)

    def finish_content(self) -> None:
        self.content.addStretch(1)


class NumberField(QWidget):
    value_changed = Signal(float)

    def __init__(
        self,
        label: str,
        unit: str,
        minimum: float,
        maximum: float,
        value: float,
        step: float,
        decimals: int,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        caption = QLabel(label.upper())
        caption.setObjectName("FieldLabel")
        self.input = QDoubleSpinBox()
        self.input.setObjectName("NumberInput")
        self.input.setLocale(QLocale.c())
        self.input.setRange(minimum, maximum)
        self.input.setDecimals(decimals)
        self.input.setSingleStep(step)
        self.input.setValue(value)
        self.input.setSuffix(f"  {unit}")
        self.input.setKeyboardTracking(False)
        self.input.setButtonSymbols(QDoubleSpinBox.ButtonSymbols.NoButtons)
        self.input.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        self.input.valueChanged.connect(self.value_changed.emit)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)
        layout.addWidget(caption)
        layout.addWidget(self.input)

    def value(self) -> float:
        return self.input.value()

    def set_value(self, value: float) -> None:
        self.input.setValue(value)


def field_row(fields: Sequence[NumberField]) -> QHBoxLayout:
    row = QHBoxLayout()
    row.setSpacing(36)
    for field in fields:
        row.addWidget(field, stretch=1)
    return row


class FigureStrip(QFrame):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("FigureStrip")
        self.row = QHBoxLayout(self)
        self.row.setContentsMargins(0, 0, 0, 0)
        self.row.setSpacing(0)
        self.tiles: list[StatTile] = []

    def show_figures(self, figures: Sequence[KeyFigure]) -> None:
        for tile in self.tiles:
            tile.hide()
            tile.deleteLater()
        self.tiles = [StatTile(figure, first=index == 0) for index, figure in enumerate(figures)]
        for tile in self.tiles:
            self.row.addWidget(tile, stretch=1)
        self.setVisible(bool(self.tiles))


class PageScrollingCanvas(FigureCanvasQTAgg):
    def wheelEvent(self, event: QWheelEvent) -> None:
        event.ignore()


class PlotPanel(QWidget):
    def __init__(self, minimum_height: int, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.canvas: PageScrollingCanvas | None = None
        self.minimum_height = minimum_height
        self.layout_ = QVBoxLayout(self)
        self.layout_.setContentsMargins(0, 0, 0, 0)

    def show_figure(self, figure: Figure) -> None:
        self.clear()
        self.canvas = PageScrollingCanvas(figure)
        self.canvas.setMinimumHeight(self.minimum_height)
        self.canvas.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.layout_.addWidget(self.canvas)

    def clear(self) -> None:
        if self.canvas is not None:
            self.canvas.hide()
            self.canvas.deleteLater()
            self.canvas = None

    def figure(self) -> Figure | None:
        return self.canvas.figure if self.canvas is not None else None
