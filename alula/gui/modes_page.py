from PySide6.QtCore import Qt
from PySide6.QtWidgets import QGridLayout, QLabel, QVBoxLayout, QWidget

from alula.aircraft import Aircraft
from alula.gui.analysis import ModesReport, modes_report
from alula.gui.components import BasePage, NumberField, PlotPanel, field_row
from alula.gui.widgets import Section
from alula.plotting import MONOCHROME_DARK_STYLE, plot_modes

TABLE_HEADERS = ("MODE", "MOTION", "RESPONSE", "DAMPING", "STABILITY")
PLOT_HEIGHT = 460


class ModesPage(BasePage):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(
            "Modes", "The natural motions of the aircraft around a trimmed flight condition.", parent
        )
        self.aircraft: Aircraft | None = None
        self.report: ModesReport | None = None
        self.table_labels: list[list[QLabel]] = []

        self.altitude = NumberField("Altitude", "m", 0.0, 15000.0, 1000.0, 100.0, 0)
        self.airspeed = NumberField("True airspeed", "m/s", 5.0, 150.0, 57.7, 1.0, 1)
        self.fields = (self.altitude, self.airspeed)
        for field in self.fields:
            field.value_changed.connect(self.recompute)

        self.inputs = Section("Flight condition")
        self.inputs.body.addLayout(field_row(self.fields))

        self.error = QLabel()
        self.error.setObjectName("ErrorText")
        self.error.setWordWrap(True)

        self.table_section = Section("Dynamic modes")
        table_widget = QWidget()
        self.table = QGridLayout(table_widget)
        self.table.setContentsMargins(0, 0, 0, 0)
        self.table.setHorizontalSpacing(28)
        self.table.setVerticalSpacing(12)
        for column, header in enumerate(TABLE_HEADERS):
            label = QLabel(header)
            label.setObjectName("FieldLabel")
            self.table.addWidget(label, 0, column)
        self.table.setColumnStretch(len(TABLE_HEADERS), 1)
        self.table_section.body.addWidget(table_widget)

        self.plot_section = Section("Eigenvalues")
        self.plot = PlotPanel(PLOT_HEIGHT)
        self.plot_section.body.addWidget(self.plot)

        for widget in (self.inputs, self.error, self.table_section, self.plot_section):
            self.content.addWidget(widget)
        self.finish_content()
        self.set_aircraft(None)

    def set_aircraft(self, aircraft: Aircraft | None) -> None:
        self.aircraft = aircraft
        has_aircraft = aircraft is not None
        self.notice.setVisible(not has_aircraft)
        self.inputs.setEnabled(has_aircraft)
        if has_aircraft:
            self.recompute()
        else:
            self._show(None)

    def recompute(self) -> None:
        if self.aircraft is None:
            return
        self._show(modes_report(self.aircraft, self.altitude.value(), self.airspeed.value()))

    def table_rows(self) -> list[list[str]]:
        return [[label.text() for label in row] for row in self.table_labels]

    def _show(self, report: ModesReport | None) -> None:
        self.report = report
        for row in self.table_labels:
            for label in row:
                label.hide()
                label.deleteLater()
        self.table_labels = []
        self.plot.clear()

        solved = report is not None and report.error is None
        self.error.setText(f"No analysis. {report.error}" if report and report.error else "")
        self.error.setVisible(bool(report and report.error))
        self.table_section.setVisible(solved)
        self.plot_section.setVisible(solved)
        if not solved:
            return

        for row_index, row in enumerate(report.rows, start=1):
            cells = (row.name, row.motion, row.timing, row.damping, row.stability)
            labels = []
            for column, text in enumerate(cells):
                label = QLabel(text)
                label.setObjectName("RowLabel" if column in (0, 1) else "RowValue")
                label.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
                self.table.addWidget(label, row_index, column)
                labels.append(label)
            self.table_labels.append(labels)
        self.plot.show_figure(plot_modes(report.modes, style=MONOCHROME_DARK_STYLE, standalone=False))
