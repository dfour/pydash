# Pydash

Pydash is a Python and PySide6 car dashboard simulator with three selectable
views:

- **Drive** — speed, RPM, gear, and driving information.
- **Engine Monitor** — coolant temperature, air/fuel ratio, oil temperature,
  and oil pressure.
- **Race** — throttle position, clutch, steering angle, traction control,
  hand brake, and lateral/longitudinal G-force readings.

Telemetry is held in the `TelemetryData` model. Demo mode generates simulated
readings; this project does not connect to a vehicle or CAN bus.

## Requirements

- Python 3
- PySide6

Install PySide6:

```bash
python -m pip install PySide6
```

## Run

Run the app from the project directory so it can find the included dashboard
image assets:

```bash
python pydash.py
```

## Controls

- Use **DRIVE**, **ENGINE MONITOR**, and **RACE** to switch dashboard views.
- **DRIVE MODE** cycles between Normal and Sport.
- **HEADLIGHTS** and **HAZARDS** toggle their indicators.
- **DEMO** toggles simulated telemetry.
- With demo mode off, use the numeric keypad: `8`/`2` adjust RPM, `6`/`4`
  change gear, `1` toggles the brake input, and `7`/`9` toggle turn signals.

