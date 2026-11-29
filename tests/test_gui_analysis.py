import math

import pytest

from alula.gui.analysis import (
    FlightRequest,
    compass_heading_deg,
    flight_report,
    modes_report,
    run_flight,
    trim_report,
)
from alula.simulation import Termination


def figure_values(report):
    return {figure.label: figure.value for figure in report.figures}


def test_trim_report_matches_primer_chapter_15(light_aircraft):
    report = trim_report(light_aircraft, altitude=0.0, airspeed=55.0, climb_angle_deg=0.0)
    assert report.error is None
    values = figure_values(report)
    assert values["Angle of attack"] == "1.13"
    assert values["Elevator"] == "-2.89"
    assert values["Throttle"] == "77.0"
    assert values["Pitch attitude"] == "1.13"


def test_trim_report_shows_rate_of_climb_and_convergence(light_aircraft):
    report = trim_report(light_aircraft, altitude=0.0, airspeed=55.0, climb_angle_deg=1.5)
    details = {row.quantity: row for row in report.details}
    assert float(details["Rate of climb"].value) == pytest.approx(55.0 * math.sin(math.radians(1.5)), abs=0.01)
    assert int(details["Newton iterations"].value) <= 5
    assert float(details["Residual acceleration"].value) < 1e-9


@pytest.mark.parametrize(
    "airspeed, climb, message",
    [(20.0, 0.0, "Angle of attack"), (75.0, 0.0, "throttle"), (55.0, 3.0, "throttle")],
)
def test_impossible_trim_explains_why(light_aircraft, airspeed, climb, message):
    report = trim_report(light_aircraft, altitude=0.0, airspeed=airspeed, climb_angle_deg=climb)
    assert report.figures == ()
    assert report.result is None
    assert message in report.error


def test_modes_report_lists_the_five_modes_in_order(light_aircraft):
    report = modes_report(light_aircraft, altitude=1000.0, airspeed=57.7)
    assert [row.name for row in report.rows] == [
        "Short period",
        "Phugoid",
        "Roll subsidence",
        "Dutch roll",
        "Spiral",
    ]
    assert all(row.stability == "stable" for row in report.rows)


def test_modes_report_formats_oscillatory_and_aperiodic_modes(light_aircraft):
    rows = {row.name: row for row in modes_report(light_aircraft, altitude=1000.0, airspeed=57.7).rows}
    assert rows["Phugoid"].timing == "period 32.68 s"
    assert rows["Phugoid"].damping == "0.119"
    assert rows["Roll subsidence"].timing.startswith("time constant")
    assert rows["Roll subsidence"].damping == "—"


def test_modes_report_explains_when_no_trim_exists(light_aircraft):
    report = modes_report(light_aircraft, altitude=1000.0, airspeed=20.0)
    assert report.rows == ()
    assert report.modes is None
    assert "Cannot trim" in report.error


@pytest.mark.parametrize("yaw_deg, heading", [(0.0, 0.0), (-10.0, 350.0), (120.0, 120.0), (-180.0, 180.0)])
def test_compass_heading_is_between_0_and_360(yaw_deg, heading):
    assert compass_heading_deg(math.radians(yaw_deg)) == pytest.approx(heading)


def test_run_flight_reports_progress_and_turns_towards_the_target(light_aircraft):
    reported = []
    request = FlightRequest(
        start_altitude=1000.0,
        start_airspeed=55.0,
        target_altitude=1000.0,
        target_heading_deg=30.0,
        target_airspeed=55.0,
        duration=20.0,
    )
    result = run_flight(light_aircraft, request, on_progress=reported.append)
    report = flight_report(result)
    assert result.termination is Termination.COMPLETED
    assert reported[-1] == pytest.approx(1.0)
    assert report.completed
    assert report.outcome == "Flight completed: 20 s simulated."
    assert float(figure_values(report)["Final heading"]) == pytest.approx(30.0, abs=2.0)


def test_flight_report_explains_an_early_stop(light_aircraft):
    request = FlightRequest(
        start_altitude=20.0,
        start_airspeed=55.0,
        target_altitude=0.0,
        target_heading_deg=0.0,
        target_airspeed=55.0,
        duration=120.0,
    )
    report = flight_report(run_flight(light_aircraft, request))
    assert not report.completed
    assert report.outcome.startswith("Flight stopped at")


def test_run_flight_rejects_an_impossible_start(light_aircraft):
    request = FlightRequest(1000.0, 90.0, 1000.0, 0.0, 55.0, 10.0)
    with pytest.raises(ValueError, match="Cannot trim"):
        run_flight(light_aircraft, request)
