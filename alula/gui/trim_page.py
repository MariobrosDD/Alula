from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget

from alula.aircraft import Aircraft
from alula.gui.aircraft_summary import SummarySection
from alula.gui.analysis import TrimReport, trim_report
from alula.gui.components import BasePage, FigureStrip, NumberField, field_row
from alula.gui.widgets import KeyValueCard, Section


class TrimPage(BasePage):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__("Trim", "Controls that hold the aircraft in steady, wings-level flight.", parent)
        self.aircraft: Aircraft | None = None
        self.report: TrimReport | None = None
        self.details: KeyValueCard | None = None

        self.altitude = NumberField("Altitude", "m", 0.0, 15000.0, 1000.0, 100.0, 0)
        self.airspeed = NumberField("True airspeed", "m/s", 5.0, 150.0, 55.0, 1.0, 1)
        self.climb_angle = NumberField("Climb angle", "deg", -15.0, 15.0, 0.0, 0.5, 1)
        self.fields = (self.altitude, self.airspeed, self.climb_angle)
        for field in self.fields:
            field.value_changed.connect(self.recompute)

        self.inputs = Section("Flight condition")
        self.inputs.body.addLayout(field_row(self.fields))
        self.figures = FigureStrip()
        self.error = QLabel()
        self.error.setObjectName("ErrorText")
        self.error.setWordWrap(True)
        self.details_slot = QWidget()
        self.details_layout = QVBoxLayout(self.details_slot)
        self.details_layout.setContentsMargins(0, 0, 0, 0)

        for widget in (self.inputs, self.figures, self.error, self.details_slot):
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
        self._show(
            trim_report(self.aircraft, self.altitude.value(), self.airspeed.value(), self.climb_angle.value())
        )

    def _show(self, report: TrimReport | None) -> None:
        self.report = report
        solved = report is not None and report.error is None
        self.figures.show_figures(report.figures if solved else ())
        self.error.setText(f"No equilibrium. {report.error}" if report and report.error else "")
        self.error.setVisible(bool(report and report.error))
        if self.details is not None:
            self.details.hide()
            self.details.deleteLater()
            self.details = None
        self.details_slot.setVisible(solved)
        if solved:
            self.details = KeyValueCard(SummarySection("Solution", report.details))
            self.details_layout.addWidget(self.details)
