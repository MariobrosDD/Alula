# Alula

A six-degree-of-freedom (6-DOF) flight dynamics simulator, written in Python and built from first principles.

The goal of Alula is to model a rigid aircraft flying through the atmosphere: aerodynamic forces and moments,
propulsion, the Newton-Euler equations of motion, trim, linear stability analysis and automatic flight control.
Every module is backed by tests and validated against published reference data.

> The *alula* is a small group of feathers on the leading edge of a bird's wing. Birds deploy it at low speed to
> delay the stall, just like the leading-edge slats of an aircraft.

## Roadmap

- [x] **Foundations**: International Standard Atmosphere, rotations (Euler angles, quaternions)
- [x] **First flight**: linear aerodynamic model, propulsion, 6-DOF equations of motion, RK4 integrator
- [x] **Equilibrium and analysis**: trim, linearisation, dynamic modes
- [x] **Control**: PID controllers and an altitude/heading autopilot
- [x] **Visualisation**: time-history plots and a 3D view of the flight

## Getting started

Requires Python 3.11 or newer.

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows
pip install -e ".[dev]"
pytest
```

## Desktop application

```bash
pip install -e ".[gui]"
alula-gui
```

Opens the Alula desktop application, built with Qt (PySide6). Four pages, one per step of the analysis:

- **Aircraft**: every parameter of the loaded aircraft file, its key figures and a to-scale top view.
- **Trim**: the angle of attack, elevator and throttle that hold steady flight, recomputed as you type.
- **Modes**: the five dynamic modes and the eigenvalue map at any flight condition.
- **Flight**: an autopilot flight simulated in the background, with time histories and ground track.

## First flight

```bash
python examples/first_flight.py
```

Trims the light aircraft at 1000 m, pulls the stick back for one second and prints how the aircraft climbs,
descends and slowly settles again: the phugoid mode, with a period of about 32 seconds.

## Dynamic modes

```bash
python examples/aircraft_modes.py
```

Linearises the trimmed aircraft and computes its five classic dynamic modes (short period, phugoid,
roll subsidence, Dutch roll and spiral) from the eigenvalues of the state matrix. The phugoid period obtained
this way agrees with the one measured in the nonlinear simulation to within 2 %.

## Autopilot

```bash
python examples/autopilot_flight.py
```

Engages a cascaded PID autopilot (altitude, heading, airspeed and turn coordination) and asks it to climb to
1200 m, turn to heading 120 and slow down to 50 m/s, all at the same time.

## Plots

Every example accepts `--plot` to open the results in a window: stacked time histories of the flight,
the ground track seen from above, or the eigenvalues of the dynamic modes. Plotting needs Matplotlib:

```bash
pip install -e ".[plots]"
python examples/autopilot_flight.py --plot
```

## 3D view

```bash
python examples/autopilot_flight.py --3d
python examples/autopilot_flight.py --gif flight.gif
```

Shows the trajectory in 3D with its shadow on the ground and the aircraft drawn at regular intervals with its
true attitude, then replays the flight as an animation that can also be saved as an animated GIF.
The aircraft model is enlarged so that it remains visible over a flight of several kilometres.

## Project layout

```
alula/          Simulator source code
alula/gui/      Desktop application (Qt)
aircraft/       Aircraft data files (geometry, mass, stability derivatives)
examples/       Runnable scripts that show the simulator in action
tests/          Unit tests, one file per module
```
