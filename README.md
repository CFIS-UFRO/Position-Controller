# Position Controller

PySide6 GUI to control a positioner using G-code.

## Run the application

The launchers install `uv`, Python 3.12, and the project dependencies into the repository on first use. Internet access is required for the initial setup.

### Linux

```bash
cd /path/to/Position-Controller
bash Linux_Position_Controller.sh
# Or
./Linux_Position_Controller.sh
```

### macOS

```bash
cd /path/to/Position-Controller
bash Mac_Position_Controller.command
# Or
./Mac_Position_Controller.command
```

If macOS blocks a downloaded launcher, enable it with:

```bash
cd /path/to/Position-Controller
xattr -dr com.apple.quarantine .
chmod +x Mac_Position_Controller.command
```

### Windows

Double-click `Windows_Position_Controller.bat`, or run it from Command Prompt (CMD):

```bat
cd /d "C:\path\to\Position-Controller"
Windows_Position_Controller.bat
```

## Developers

### Developer execution

With `uv` already installed:

```bash
cd /path/to/Position-Controller/app
uv run python main.py
```

### Code structure

`app/src/core` contains GUI-independent Python code.
`app/src/gui` contains the PySide6 interface.

### Test port

The serial-port list always ends with `Test port (echo)`, so you can test communication
without connecting physical hardware. It behaves like a loopback plug wired to a serial port: every
byte sent to it is received back unchanged, and the terminal shows both the `TX` and `RX` lines.

### Releases and updates

Updates are published through [GitHub Releases](https://github.com/CFIS-UFRO/Position-Controller/releases).

The release workflow requires Git, push access to the repository, and the GitHub CLI (`gh`).

Run the platform launcher with the `release` argument:

```bash
cd /path/to/Position-Controller
./Linux_Position_Controller.sh release
./Mac_Position_Controller.command release
```

On Windows:

```bat
cd /d "C:\path\to\Position-Controller"
Windows_Position_Controller.bat release
```
