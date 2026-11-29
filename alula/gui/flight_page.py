from PySide6.QtCore import QObject, Qt, QThread, Signal
from PySide6.QtWidgets import QLabel, QProgressBar, QPushButton, QTabWidget, QWidget

from alula.aircraft import Aircraft
from alula.gui.analysis import FlightRequest, flight_report, run_flight
from alula.gui.components import BasePage, FigureStrip, NumberField, PlotPanel, field_row
from alula.gui.widgets import Section
from alula.plotting import MONOCHROME_DARK_STYLE, plot_flight, plot_ground_track
from alula.simulation import SimulationResult

TIME_HISTORY_HEIGHT = 1250
GROUND_TRACK_HEIGHT = 620
PROGRESS_STEPS = 1000


class FlightCancelled(Exception):
    pass


class FlightWorker(QObject):
    progressed = Signal(float)
    succeeded = Signal(object)
    failed = Signal(str)
    cancelled = Signal()

    def __init__(self, aircraft: Aircraft, request: FlightRequest) -> None:
        super().__init__()
        self.aircraft = aircraft
        self.request = request
        self.cancel_requested = False

    def run(self) -> None:
        try:
            result = run_flight(self.aircraft, self.request, self._report_progress)
        except FlightCancelled:
            self.cancelled.emit()
        except ValueError as error:
            self.failed.emit(str(error))
        else:
            self.succeeded.emit(result)

    def cancel(self) -> None:
        self.cancel_requested = True

    def _report_progress(self, fraction: float) -> None:
        if self.cancel_requested:
            raise FlightCancelled
        self.progressed.emit(fraction)


class FlightPage(BasePage):
    flight_finished = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__("Flight", "Simulate a flight with the autopilot holding altitude, heading and airspeed.", parent)
        self.aircraft: Aircraft | None = None
        self.result: SimulationResult | None = None
        self.thread: QThread | None = None
        self.worker: FlightWorker | None = None

        self.start_altitude = NumberField("Altitude", "m", 0.0, 15000.0, 1000.0, 100.0, 0)
        self.start_airspeed = NumberField("True airspeed", "m/s", 5.0, 150.0, 55.0, 1.0, 1)
        self.target_altitude = NumberField("Altitude", "m", 0.0, 15000.0, 1200.0, 100.0, 0)
        self.target_heading = NumberField("Heading", "deg", 0.0, 359.0, 120.0, 5.0, 0)
        self.target_airspeed = NumberField("True airspeed", "m/s", 5.0, 150.0, 50.0, 1.0, 1)
        self.duration = NumberField("Duration", "s", 10.0, 1200.0, 240.0, 10.0, 0)

        self.start_section = Section("Start · trimmed, heading 000")
        self.start_section.body.addLayout(field_row((self.start_altitude, self.start_airspeed, self.duration)))
        self.targets_section = Section("Autopilot targets")
        self.targets_section.body.addLayout(
            field_row((self.target_altitude, self.target_heading, self.target_airspeed))
        )

        self.run_button = QPushButton("RUN FLIGHT")
        self.run_button.setObjectName("OutlineButton")
        self.run_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.run_button.clicked.connect(self.start_flight)
        self.header_actions.addWidget(self.run_button, alignment=Qt.AlignmentFlag.AlignBottom)

        self.progress = QProgressBar()
        self.progress.setObjectName("Progress")
        self.progress.setRange(0, PROGRESS_STEPS)
        self.progress.setTextVisible(False)
        self.progress.setFixedHeight(2)
        self.progress.hide()

        self.outcome = QLabel()
        self.outcome.setObjectName("Outcome")
        self.outcome.setWordWrap(True)
        self.figures = FigureStrip()
        self.figures.hide()

        self.history_plot = PlotPanel(TIME_HISTORY_HEIGHT)
        self.track_plot = PlotPanel(GROUND_TRACK_HEIGHT)
        self.plots = QTabWidget()
        self.plots.setObjectName("PlotTabs")
        self.plots.addTab(self.history_plot, "TIME HISTORIES")
        self.plots.addTab(self.track_plot, "GROUND TRACK")
        self.plots.hide()

        for widget in (
            self.start_section,
            self.targets_section,
            self.progress,
            self.outcome,
            self.figures,
            self.plots,
        ):
            self.content.addWidget(widget)
        self.finish_content()
        self.set_aircraft(None)

    def set_aircraft(self, aircraft: Aircraft | None) -> None:
        self.cancel_flight()
        self.aircraft = aircraft
        has_aircraft = aircraft is not None
        self.notice.setVisible(not has_aircraft)
        self.start_section.setEnabled(has_aircraft)
        self.targets_section.setEnabled(has_aircraft)
        self.run_button.setEnabled(has_aircraft)
        self._clear_results()

    def request(self) -> FlightRequest:
        return FlightRequest(
            start_altitude=self.start_altitude.value(),
            start_airspeed=self.start_airspeed.value(),
            target_altitude=self.target_altitude.value(),
            target_heading_deg=self.target_heading.value(),
            target_airspeed=self.target_airspeed.value(),
            duration=self.duration.value(),
        )

    def is_running(self) -> bool:
        return self.thread is not None

    def start_flight(self) -> None:
        if self.aircraft is None or self.is_running():
            return
        self._clear_results()
        self._set_inputs_enabled(False)
        self.progress.setValue(0)
        self.progress.show()
        self.outcome.setText("Simulating…")
        self.outcome.show()

        self.thread = QThread(self)
        self.worker = FlightWorker(self.aircraft, self.request())
        self.worker.moveToThread(self.thread)
        self.thread.started.connect(self.worker.run)
        self.worker.progressed.connect(self._on_progress)
        self.worker.succeeded.connect(self._on_success)
        self.worker.failed.connect(self._on_failure)
        self.worker.cancelled.connect(self._on_cancelled)
        for signal in (self.worker.succeeded, self.worker.failed, self.worker.cancelled):
            signal.connect(self.thread.quit)
        self.thread.finished.connect(self._release_thread)
        self.thread.start()

    def cancel_flight(self) -> None:
        if self.worker is not None:
            self.worker.cancel()
        if self.thread is not None:
            self.thread.quit()
            self.thread.wait()
            self._release_thread()

    def _on_progress(self, fraction: float) -> None:
        self.progress.setValue(round(fraction * PROGRESS_STEPS))

    def _on_success(self, result: SimulationResult) -> None:
        self.result = result
        report = flight_report(result)
        self.progress.hide()
        self.outcome.setText(report.outcome)
        self.figures.show_figures(report.figures)
        self.history_plot.show_figure(plot_flight(result, style=MONOCHROME_DARK_STYLE, standalone=False))
        self.track_plot.show_figure(
            plot_ground_track(result.history(), style=MONOCHROME_DARK_STYLE, standalone=False)
        )
        self.plots.show()
        self.flight_finished.emit()

    def _on_failure(self, message: str) -> None:
        self.progress.hide()
        self.outcome.setText(f"Cannot fly. {message}")
        self.flight_finished.emit()

    def _on_cancelled(self) -> None:
        self.progress.hide()
        self.outcome.setText("Flight cancelled.")

    def _release_thread(self) -> None:
        if self.thread is not None:
            self.thread.deleteLater()
        if self.worker is not None:
            self.worker.deleteLater()
        self.thread = None
        self.worker = None
        self._set_inputs_enabled(self.aircraft is not None)

    def _set_inputs_enabled(self, enabled: bool) -> None:
        self.start_section.setEnabled(enabled)
        self.targets_section.setEnabled(enabled)
        self.run_button.setEnabled(enabled)

    def _clear_results(self) -> None:
        self.result = None
        self.progress.hide()
        self.outcome.hide()
        self.figures.show_figures(())
        self.history_plot.clear()
        self.track_plot.clear()
        self.plots.hide()
