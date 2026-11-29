import math
from collections.abc import Callable
from dataclasses import dataclass

import numpy as np

from alula.aircraft import Aircraft
from alula.autopilot import Autopilot, AutopilotTargets
from alula.gui.aircraft_summary import KeyFigure, SummaryRow
from alula.linear_analysis import AircraftModes, Mode, aircraft_modes, linearize
from alula.rotations import euler_from_quaternion
from alula.simulation import SimulationResult, Termination, simulate
from alula.trim import TrimResult, trim

FLIGHT_TIME_STEP = 0.02
NOT_APPLICABLE = "—"


@dataclass(frozen=True)
class TrimReport:
    figures: tuple[KeyFigure, ...]
    details: tuple[SummaryRow, ...]
    error: str | None = None
    result: TrimResult | None = None


@dataclass(frozen=True)
class ModeRow:
    name: str
    motion: str
    timing: str
    damping: str
    stability: str


@dataclass(frozen=True)
class ModesReport:
    rows: tuple[ModeRow, ...]
    modes: AircraftModes | None = None
    error: str | None = None


@dataclass(frozen=True)
class FlightRequest:
    start_altitude: float
    start_airspeed: float
    target_altitude: float
    target_heading_deg: float
    target_airspeed: float
    duration: float


@dataclass(frozen=True)
class FlightReport:
    figures: tuple[KeyFigure, ...]
    outcome: str
    completed: bool


def trim_report(aircraft: Aircraft, altitude: float, airspeed: float, climb_angle_deg: float) -> TrimReport:
    climb_angle = math.radians(climb_angle_deg)
    try:
        result = trim(aircraft, altitude, airspeed, flight_path_angle=climb_angle)
    except ValueError as error:
        return TrimReport(figures=(), details=(), error=str(error))

    pitch = euler_from_quaternion(result.state.quaternion).pitch
    figures = (
        KeyFigure("Angle of attack", f"{math.degrees(result.alpha):.2f}", "deg"),
        KeyFigure("Elevator", f"{math.degrees(result.controls.elevator):.2f}", "deg"),
        KeyFigure("Throttle", f"{100.0 * result.controls.throttle:.1f}", "%"),
        KeyFigure("Pitch attitude", f"{math.degrees(pitch):.2f}", "deg"),
    )
    details = (
        SummaryRow("Rate of climb", f"{airspeed * math.sin(climb_angle):.2f}", "m/s"),
        SummaryRow("Newton iterations", str(result.iterations), "-"),
        SummaryRow("Residual acceleration", f"{result.residual:.1e}", "m/s²"),
    )
    return TrimReport(figures=figures, details=details, result=result)


def modes_report(aircraft: Aircraft, altitude: float, airspeed: float) -> ModesReport:
    try:
        modes = aircraft_modes(linearize(aircraft, trim(aircraft, altitude, airspeed)))
    except ValueError as error:
        return ModesReport(rows=(), error=str(error))

    rows = (
        _mode_row("Short period", "pitch and angle of attack", modes.short_period),
        _mode_row("Phugoid", "altitude and airspeed", modes.phugoid),
        _mode_row("Roll subsidence", "roll rate", modes.roll_subsidence),
        _mode_row("Dutch roll", "yaw and roll", modes.dutch_roll),
        _mode_row("Spiral", "heading and bank", modes.spiral),
    )
    return ModesReport(rows=rows, modes=modes)


def run_flight(
    aircraft: Aircraft,
    request: FlightRequest,
    on_progress: Callable[[float], None] | None = None,
) -> SimulationResult:
    trimmed = trim(aircraft, request.start_altitude, request.start_airspeed)
    targets = AutopilotTargets(
        altitude=request.target_altitude,
        heading=math.radians(request.target_heading_deg),
        airspeed=request.target_airspeed,
    )
    autopilot = Autopilot(targets, trimmed, FLIGHT_TIME_STEP)
    return simulate(aircraft, trimmed.state, autopilot, request.duration, FLIGHT_TIME_STEP, on_progress)


def flight_report(result: SimulationResult) -> FlightReport:
    history = result.history()
    figures = (
        KeyFigure("Final altitude", f"{history.altitude[-1]:.0f}", "m"),
        KeyFigure("Final airspeed", f"{history.airspeed[-1]:.1f}", "m/s"),
        KeyFigure("Final heading", f"{compass_heading_deg(history.yaw[-1]):03.0f}", "deg"),
        KeyFigure("Maximum bank", f"{np.degrees(np.abs(history.roll)).max():.1f}", "deg"),
        KeyFigure("Maximum alpha", f"{np.degrees(history.alpha).max():.1f}", "deg"),
    )
    completed = result.termination is Termination.COMPLETED
    if completed:
        outcome = f"Flight completed: {result.final_time:.0f} s simulated."
    else:
        detail = f" {result.termination_message}" if result.termination_message else ""
        outcome = f"Flight stopped at {result.final_time:.1f} s: {result.termination.value}.{detail}"
    return FlightReport(figures=figures, outcome=outcome, completed=completed)


def compass_heading_deg(yaw: float) -> float:
    return math.degrees(yaw) % 360.0


def _mode_row(name: str, motion: str, mode: Mode) -> ModeRow:
    if mode.is_oscillatory:
        timing = f"period {mode.period:.2f} s"
        damping = f"{mode.damping_ratio:.3f}"
    else:
        timing = f"time constant {mode.time_constant:.2f} s"
        damping = NOT_APPLICABLE
    return ModeRow(name, motion, timing, damping, "stable" if mode.is_stable else "UNSTABLE")
