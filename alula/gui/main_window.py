from pathlib import Path

from PySide6.QtCore import QEvent, Qt, Signal
from PySide6.QtGui import (
    QAction,
    QColor,
    QIcon,
    QKeySequence,
    QPainter,
    QPaintEvent,
    QPixmap,
    QResizeEvent,
)
from PySide6.QtWidgets import (
    QButtonGroup,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from alula import __version__
from alula.aircraft import Aircraft, load_aircraft
from alula.gui.aircraft_page import AircraftPage
from alula.gui.assets import APP_ICON_PNG, LOGO_MARK_PNG
from alula.gui.flight_page import FlightPage
from alula.gui.modes_page import ModesPage
from alula.gui.trim_page import TrimPage
from alula.gui.theme import STYLE_SHEET, WINDOW_EDGE
from alula.gui.title_bar import ResizeGrip, TitleBar, create_resize_grips
from alula.gui.widgets import warning_pixmap

APPLICATION_NAME = "Alula"
TAGLINE = "6-DOF flight dynamics"
DEFAULT_AIRCRAFT_FILE = Path(__file__).resolve().parents[2] / "aircraft" / "light_aircraft.toml"
AIRCRAFT_FILE_FILTER = "Aircraft files (*.toml)"
EMPTY_STATUS = "Open an aircraft file to begin"
WARNING_ICON_SIZE = 44
SIDEBAR_WIDTH = 220
LOGO_MARK_SIZE = 26
WINDOW_EDGE_WIDTH = 1
ABOUT_TEXT = (
    f"<h3>{APPLICATION_NAME} {__version__}</h3>"
    "<p>A six-degree-of-freedom flight dynamics simulator, built from first principles.</p>"
    "<p>The <i>alula</i> is a small group of feathers on the leading edge of a bird's wing "
    "that delays the stall at low speed.</p>"
)


class MainWindow(QMainWindow):
    aircraft_loaded = Signal(object)
    aircraft_removed = Signal()

    def __init__(
        self, aircraft_file: Path | None = DEFAULT_AIRCRAFT_FILE, parent: QWidget | None = None
    ) -> None:
        super().__init__(parent)
        self.aircraft: Aircraft | None = None
        self.aircraft_file: Path | None = None
        self.navigation_buttons: dict[str, QPushButton] = {}
        self.resize_grips: list[ResizeGrip] = []

        self.setWindowFlags(
            Qt.WindowType.Window
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowSystemMenuHint
            | Qt.WindowType.WindowMinMaxButtonsHint
        )
        self.title_bar = TitleBar()
        self.setMenuWidget(self.title_bar)
        self.windowTitleChanged.connect(self.title_bar.set_title)
        self.setWindowTitle(APPLICATION_NAME)
        self.setWindowIcon(QIcon(str(APP_ICON_PNG)))
        self.setStyleSheet(STYLE_SHEET)
        self.resize(1280, 820)

        self.pages = QStackedWidget()
        self.navigation = QButtonGroup(self)
        self.navigation.setExclusive(True)
        self.sidebar = self._create_sidebar()

        self.aircraft_page = AircraftPage()
        self.aircraft_page.open_requested.connect(self.open_aircraft_dialog)
        self.aircraft_page.remove_requested.connect(self.remove_aircraft)
        self.add_page("Aircraft", self.aircraft_page)

        self.trim_page = TrimPage()
        self.modes_page = ModesPage()
        self.flight_page = FlightPage()
        self.analysis_pages = (self.trim_page, self.modes_page, self.flight_page)
        for name, page in zip(("Trim", "Modes", "Flight"), self.analysis_pages):
            self.add_page(name, page)
            self.aircraft_loaded.connect(page.set_aircraft)
            self.aircraft_removed.connect(lambda page=page: page.set_aircraft(None))

        central = QWidget()
        layout = QHBoxLayout(central)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self.sidebar)
        layout.addWidget(self.pages, stretch=1)
        self.setCentralWidget(central)

        self._create_menus()
        self.statusBar().setSizeGripEnabled(False)
        self.statusBar().showMessage(EMPTY_STATUS)
        self.resize_grips = create_resize_grips(self)
        self._sync_frame()
        self.show_page("Aircraft")
        self._refresh_actions()

        if aircraft_file is not None and aircraft_file.exists():
            self.load_aircraft(aircraft_file)

    def add_page(self, name: str, page: QWidget) -> None:
        index = self.pages.addWidget(page)
        button = QPushButton(f"{index + 1:02d}    {name}")
        button.setObjectName("NavButton")
        button.setCheckable(True)
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        button.clicked.connect(lambda: self.pages.setCurrentIndex(index))
        self.navigation.addButton(button)
        self.navigation_layout.addWidget(button)
        self.navigation_buttons[name] = button

    def show_page(self, name: str) -> None:
        self.navigation_buttons[name].click()

    def current_page_name(self) -> str:
        return next(name for name, button in self.navigation_buttons.items() if button.isChecked())

    def load_aircraft(self, path: Path) -> bool:
        try:
            aircraft = load_aircraft(path)
        except (OSError, ValueError) as error:
            QMessageBox.critical(self, "Cannot open aircraft", f"{path.name}\n\n{error}")
            return False

        self.aircraft = aircraft
        self.aircraft_file = path
        self.aircraft_page.show_aircraft(aircraft, path)
        self.setWindowTitle(f"{APPLICATION_NAME} - {aircraft.name}")
        self.statusBar().showMessage(f"Loaded {path}")
        self._refresh_actions()
        self.aircraft_loaded.emit(aircraft)
        return True

    def remove_aircraft(self) -> bool:
        if self.aircraft is None or not self.confirm_removal(self.aircraft.name):
            return False
        removed_name = self.aircraft.name
        self.aircraft = None
        self.aircraft_file = None
        self.aircraft_page.show_empty()
        self.setWindowTitle(APPLICATION_NAME)
        self.statusBar().showMessage(f"Removed {removed_name}. {EMPTY_STATUS}")
        self._refresh_actions()
        self.aircraft_removed.emit()
        return True

    def confirm_removal(self, aircraft_name: str) -> bool:
        dialog = removal_dialog(self, aircraft_name)
        dialog.exec()
        return dialog.clickedButton() is dialog.button(QMessageBox.StandardButton.Discard)

    def _refresh_actions(self) -> None:
        self.remove_action.setEnabled(self.aircraft is not None)

    def open_aircraft_dialog(self) -> None:
        start_folder = self.aircraft_file.parent if self.aircraft_file else Path.cwd()
        path, _ = QFileDialog.getOpenFileName(
            self, "Open aircraft", str(start_folder), AIRCRAFT_FILE_FILTER
        )
        if path:
            self.load_aircraft(Path(path))

    def show_about(self) -> None:
        QMessageBox.about(self, f"About {APPLICATION_NAME}", ABOUT_TEXT)

    def closeEvent(self, event) -> None:
        self.flight_page.cancel_flight()
        super().closeEvent(event)

    def has_frame(self) -> bool:
        return not (self.isMaximized() or self.isFullScreen())

    def _sync_frame(self) -> None:
        framed = self.has_frame()
        edge = WINDOW_EDGE_WIDTH if framed else 0
        self.setContentsMargins(edge, edge, edge, edge)
        self.title_bar.sync_window_state(maximized=not framed)
        for grip in self.resize_grips:
            grip.setVisible(framed)
            grip.place(self.width(), self.height())
        self.update()

    def changeEvent(self, event: QEvent) -> None:
        super().changeEvent(event)
        if event.type() is QEvent.Type.WindowStateChange:
            self._sync_frame()

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        for grip in self.resize_grips:
            grip.place(self.width(), self.height())

    def paintEvent(self, event: QPaintEvent) -> None:
        super().paintEvent(event)
        if self.has_frame():
            painter = QPainter(self)
            painter.setPen(QColor(WINDOW_EDGE))
            painter.drawRect(self.rect().adjusted(0, 0, -1, -1))
            painter.end()

    def _create_sidebar(self) -> QFrame:
        sidebar = QFrame()
        sidebar.setObjectName("Sidebar")
        sidebar.setFixedWidth(SIDEBAR_WIDTH)
        layout = QVBoxLayout(sidebar)
        layout.setContentsMargins(14, 36, 14, 20)
        layout.setSpacing(2)
        self.logo = QLabel()
        self.logo.setObjectName("LogoMark")
        self.logo.setPixmap(
            QPixmap(str(LOGO_MARK_PNG)).scaled(
                LOGO_MARK_SIZE,
                LOGO_MARK_SIZE,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
        )
        name = QLabel(APPLICATION_NAME)
        name.setObjectName("AppName")
        brand = QHBoxLayout()
        brand.setContentsMargins(14, 0, 0, 0)
        brand.setSpacing(12)
        brand.addWidget(self.logo)
        brand.addWidget(name)
        brand.addStretch(1)
        tagline = QLabel(TAGLINE)
        tagline.setObjectName("AppTagline")
        layout.addLayout(brand)
        layout.addWidget(tagline)
        self.navigation_layout = QVBoxLayout()
        self.navigation_layout.setSpacing(4)
        layout.addLayout(self.navigation_layout)
        layout.addStretch(1)
        version = QLabel(f"v{__version__}")
        version.setObjectName("Version")
        layout.addWidget(version)
        return sidebar

    def _create_menus(self) -> None:
        self.open_action = QAction("&Open aircraft...", self)
        self.open_action.setShortcut(QKeySequence.StandardKey.Open)
        self.open_action.triggered.connect(self.open_aircraft_dialog)

        self.remove_action = QAction("&Remove aircraft...", self)
        self.remove_action.setShortcut(QKeySequence.StandardKey.Close)
        self.remove_action.triggered.connect(self.remove_aircraft)

        self.quit_action = QAction("&Quit", self)
        self.quit_action.setShortcut(QKeySequence.StandardKey.Quit)
        self.quit_action.triggered.connect(self.close)

        self.about_action = QAction(f"&About {APPLICATION_NAME}", self)
        self.about_action.triggered.connect(self.show_about)

        file_menu = self.title_bar.menu_bar.addMenu("&File")
        file_menu.addAction(self.open_action)
        file_menu.addAction(self.remove_action)
        file_menu.addSeparator()
        file_menu.addAction(self.quit_action)

        help_menu = self.title_bar.menu_bar.addMenu("&Help")
        help_menu.addAction(self.about_action)


def removal_dialog(parent: QWidget, aircraft_name: str) -> QMessageBox:
    dialog = QMessageBox(parent)
    dialog.setObjectName("RemovalDialog")
    dialog.setIconPixmap(warning_pixmap(WARNING_ICON_SIZE))
    dialog.setWindowTitle("Remove aircraft")
    dialog.setText(f"Remove {aircraft_name} from {APPLICATION_NAME}?")
    dialog.setInformativeText(
        "Its data will no longer be shown. The aircraft file on disk is not deleted "
        "and can be opened again at any time."
    )
    remove = dialog.addButton(QMessageBox.StandardButton.Discard)
    remove.setText("Remove")
    remove.setObjectName("DialogButton")
    cancel = dialog.addButton(QMessageBox.StandardButton.Cancel)
    cancel.setObjectName("DialogButton")
    dialog.setDefaultButton(cancel)
    dialog.setEscapeButton(cancel)
    return dialog
