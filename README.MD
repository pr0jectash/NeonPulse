# NeonPulse

English | [日本語](README.JA.MD)

NeonPulse is a Python and PySide6 desktop app that displays Linux system stats on a second monitor. It doubles as a hands-on learning project. Change the layout and follow a sensor reading all the way to a graph or gauge.

## Screenshot

![NeonPulse with CPU stats on the left, network, storage and processes in the center, and memory, Codex and GPU panels on the right](docs/screenshot.png)

This 1920 × 720 example uses sample process data. Codex polling was off and no GPU was detected when the screenshot was taken.

## Features

- Track CPU, memory and GPU usage with circular gauges and graphs.
- See network transfer rates, disk reads and writes, and resource usage by process.
- Check the date, time, system uptime and Codex usage limits on the same screen.

## Requirements

- Linux and Python 3.13 (tested with 3.13.18)
- PySide6 for the interface and drawing, psutil for system data, and python-dotenv for local settings
- Storage monitoring requires `lsblk`. NVIDIA GPU monitoring requires NVML. To see Codex usage limits, sign in to Codex.

[pyproject.toml](pyproject.toml) lists direct dependencies. [requirements.txt](requirements.txt) pins the versions of all packages, including indirect dependencies.

## Installation

Run these commands from the project root. They preserve any existing `.env` file.

```bash
python3.13 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

## Usage

```bash
.venv/bin/python main.py
```

NeonPulse opens a borderless window on the selected display and starts monitoring. Focus the window and press **Esc** to quit.

To add NeonPulse to the Linux application menu, run the following command. Append `--autostart` to launch it at login.

```bash
.venv/bin/python packaging/install_desktop.py
```

The installer uses the current project location and Python interpreter by default. To override them, set `NEONPULSE_ROOT` and `NEONPULSE_PYTHON` in `.env`. Run the installer again if you move the project. Keep local settings and logs private.

## Configuration

The defaults work without a configuration file. To customize them, create `.env` in the project root using the example below and restart NeonPulse.

```dotenv
NEONPULSE_SCREEN=
NEONPULSE_CODEX=
NEONPULSE_ROOT=
NEONPULSE_PYTHON=
NEONPULSE_PROCESS_LABELS='*flask*=FLASK
*django*=DJANGO'
```

| Variable | What to set |
| --- | --- |
| `NEONPULSE_SCREEN` | A display name such as `DP-1`. If blank, NeonPulse looks for a display matching the configured resolution, then falls back to the primary display. |
| `NEONPULSE_CODEX` | Path to the Codex executable. Leave blank for automatic detection. |
| `NEONPULSE_PROCESS_LABELS` | Custom process names. Use one pattern per line, e.g. `*flask*=FLASK`. The first match takes precedence over built-in rules. |
| `NEONPULSE_ROOT`, `NEONPULSE_PYTHON` | Project and interpreter paths for the menu installer. Usually left blank. |

Edit [config/settings.py](config/settings.py) for window dimensions and sampling intervals, and [config/theme.py](config/theme.py) for colors and fonts.

## Customization

### Change the color theme

In `config/theme.py`, edit `BACKGROUND_COLOR` for the background and `TEXT_PRIMARY` for the main text. To change only the clock, assign a color directly to `SYSTEM_TIME_COLOR`.

### Change fonts

`FONT_FAMILY` sets the shared typeface. To change just the clock, adjust `SYSTEM_TIME_FONT_FAMILY` and `SYSTEM_TIME_FONT_PIXELS`.

### Change the layout

| Goal | Where to start |
| --- | --- |
| Change the resolution | Set `WINDOW_WIDTH` and `WINDOW_HEIGHT` in [config/settings.py](config/settings.py). The default is 1920 × 720. |
| Move panels or adjust their relative widths | `MainWindow` in [panels/main_window.py](panels/main_window.py) defines the overall layout. |
| Resize or redesign one panel | Start with `panels/*_panel.py` and its views, such as [panels/cpu/main_view.py](panels/cpu/main_view.py). |
| Change how a metric is measured | Edit the relevant file in `monitors/`. [core/monitor_manager.py](core/monitor_manager.py) distributes the readings. |

You can choose any resolution. If you change the aspect ratio significantly, adjust the overall layout first, then fine-tune margins and widget sizes inside each panel.

### Follow the CPU gauge through the code

The display code follows **panels → widgets → drawing**.

1. The [CPU view](panels/cpu/main_view.py) positions the gauge and graph.
2. The [gauge widget](widgets/meters/circular_01.py) updates the display as readings arrive.
3. The [drawing functions](drawing/circular.py) paint the arcs and tick marks.

Start with step 1 to move the gauge, step 2 to change how it moves, or step 3 to change its shape. Changes to shared widgets affect every view that uses them.

### Add a metric

1. Add a reader in `monitors/`. See `read()` in [cpu_monitor.py](monitors/cpu_monitor.py) for an example.
2. Read the value in [MonitorManager](core/monitor_manager.py)'s `update_all()` and emit a signal like `cpu_updated`.
3. In [MainWindow](panels/main_window.py), connect the signal to the panel's `update_data()` method and place the new widget.

### Adjust update intervals

**Sampling and drawing run at different rates.** By default, NeonPulse samples metrics such as CPU usage once a second and animates at about 24 frames per second. It smooths the displayed values between readings. Adjust `SENSOR_INTERVAL_MS` for sampling and `ANIMATION_FPS` for animation.

### Port to Windows

You can reuse the interface by adapting the Linux-specific code in `monitors/`. Start with `/proc` for CPU information and uptime, `lsblk` for storage, and `libnvidia-ml.so.1` for GPU data. Keep the same keys and units in each reader's output to minimize changes to the panels.

Windows support is untested. Check startup commands, fonts and time zone settings on your system as well.

## Project Structure

| File or directory | Role |
| --- | --- |
| [main.py](main.py) | Starts and stops the app and GUI watchdog |
| [config/](config/) | Display settings, theme and process labels |
| [monitors/](monitors/) → [core/](core/) | Collect readings and send them to panels |
| [history/](history/) | Stores recent readings for graphs |
| [panels/](panels/) → [widgets/](widgets/) → [drawing/](drawing/) | Layout, widget behavior, and rendering of shapes and text |
| [logger/](logger/) | Logs events and checks GUI responsiveness |
| [packaging/](packaging/) | Generates Linux desktop entries |
| [tests/](tests/) | Tests data collection and display |

## Troubleshooting

### The window opens on the wrong display or doesn't fit

Check `NEONPULSE_SCREEN`, `WINDOW_WIDTH` and `WINDOW_HEIGHT`. Selecting another display doesn't automatically resize the window.

### Readings stop updating after a long session

NeonPulse currently uses Python 3.13 because Python 3.14 repeatedly raised exceptions while adding readings to the history buffer. The cause is still unknown, and a long-term fix has yet to be confirmed. If it happens again, check `logs/neonpulse.log` and the terminal where you started the app.

### Codex usage limits are missing

By default, NeonPulse queries the Codex `app-server` every five minutes using your existing sign-in. Changes to the protocol or response format may interrupt updates. Check the [usage reader](monitors/codex_usage_reader.py) and [monitor](monitors/chat_gpt_monitor.py). If you don't use this feature, set `CHAT_GPT_ENABLED` to `False`.

## Acknowledgements

NeonPulse uses the following open source projects.

- [Python](https://www.python.org/)
- [PySide6 / Qt for Python](https://doc.qt.io/qtforpython-6/)
- [psutil](https://github.com/giampaolo/psutil)
- [python-dotenv](https://github.com/theskumar/python-dotenv)

Thank you to the developers and communities who build and maintain these tools.

## License

Feel free to study, modify and redistribute NeonPulse. Improvements and adaptations for your setup are up to you.

If you turn this project into a commercial product, use a name other than NeonPulse. No payment or contact is required. See the [license terms](LICENSE) for details.
