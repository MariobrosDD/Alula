import pytest

from alula.gui.flight_page import FlightPage
from alula.simulation import Termination

FLIGHT_TIMEOUT_MS = 60_000


@pytest.fixture
def page(qtbot):
    flight_page = FlightPage()
    qtbot.addWidget(flight_page)
    yield flight_page
    flight_page.cancel_flight()


@pytest.fixture
def loaded(page, light_aircraft):
    page.set_aircraft(light_aircraft)
    page.duration.set_value(20.0)
    page.target_heading.set_value(30.0)
    page.target_altitude.set_value(1000.0)
    page.target_airspeed.set_value(55.0)
    return page


def fly(qtbot, page):
    with qtbot.waitSignal(page.flight_finished, timeout=FLIGHT_TIMEOUT_MS):
        page.run_button.click()
    qtbot.waitUntil(lambda: not page.is_running(), timeout=FLIGHT_TIMEOUT_MS)


def test_without_aircraft_the_flight_cannot_start(page):
    assert not page.notice.isHidden()
    assert not page.run_button.isEnabled()
    page.start_flight()
    assert not page.is_running()


def test_request_reflects_the_inputs(loaded):
    request = loaded.request()
    assert (request.start_altitude, request.start_airspeed, request.duration) == (1000.0, 55.0, 20.0)
    assert (request.target_altitude, request.target_heading_deg, request.target_airspeed) == (1000.0, 30.0, 55.0)


def test_runs_in_the_background_and_shows_the_results(qtbot, loaded):
    fly(qtbot, loaded)
    assert loaded.result.termination is Termination.COMPLETED
    assert loaded.outcome.text() == "Flight completed: 20 s simulated."
    assert [tile.label.text() for tile in loaded.figures.tiles] == [
        "FINAL ALTITUDE",
        "FINAL AIRSPEED",
        "FINAL HEADING",
        "MAXIMUM BANK",
        "MAXIMUM ALPHA",
    ]
    assert float(loaded.figures.tiles[2].value.text()) == pytest.approx(30.0, abs=2.0)
    assert loaded.history_plot.figure() is not None
    assert loaded.track_plot.figure() is not None
    assert not loaded.plots.isHidden()
    assert loaded.progress.isHidden()


def test_inputs_are_locked_while_flying_and_released_afterwards(qtbot, loaded):
    with qtbot.waitSignal(loaded.flight_finished, timeout=FLIGHT_TIMEOUT_MS):
        loaded.start_flight()
        assert loaded.is_running()
        assert not loaded.run_button.isEnabled()
        assert not loaded.start_section.isEnabled()
    qtbot.waitUntil(lambda: not loaded.is_running(), timeout=FLIGHT_TIMEOUT_MS)
    assert loaded.run_button.isEnabled()
    assert loaded.targets_section.isEnabled()


def test_impossible_start_reports_why(qtbot, loaded):
    loaded.start_airspeed.set_value(140.0)
    fly(qtbot, loaded)
    assert loaded.outcome.text().startswith("Cannot fly.")
    assert "throttle" in loaded.outcome.text()
    assert loaded.result is None


def test_a_running_flight_can_be_cancelled(qtbot, loaded):
    loaded.duration.set_value(1200.0)
    loaded.start_flight()
    loaded.cancel_flight()
    assert not loaded.is_running()
    qtbot.waitUntil(lambda: loaded.outcome.text() == "Flight cancelled.", timeout=FLIGHT_TIMEOUT_MS)
    assert loaded.result is None
    assert loaded.run_button.isEnabled()


def test_changing_aircraft_clears_previous_results(qtbot, loaded, light_aircraft):
    fly(qtbot, loaded)
    loaded.set_aircraft(light_aircraft)
    assert loaded.result is None
    assert loaded.figures.tiles == []
    assert loaded.plots.isHidden()
