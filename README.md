# Speed Reader

A Windows system tray application for speed reading using RSVP (Rapid Serial Visual Presentation). Select text in any application, press a hotkey, and read at your own pace.

**RSVP** displays words one at a time at a fixed position, eliminating eye movement and enabling faster reading speeds while maintaining comprehension.

![Screenshot](screenshot.png)

## Features

### Core Reading
- **Global Hotkey Capture** - Select text anywhere and press `Alt+Shift+Z` (configurable) to start reading
- **Wide Speed Range** - 60-900 WPM, adjustable via slider (rounded to nearest 10)
- **Smart Punctuation Pauses** - Configurable pause multipliers for commas, sentence endings, and paragraphs
- **Paragraph Detection** - Visual break between paragraphs with extended pause

### ORP (Optimal Recognition Point)
- **Focus Anchor Highlighting** - Highlights the optimal letter in each word for faster recognition
- **Fixed-Position Alignment** - Words shift left/right so the highlighted letter stays at a fixed screen position—your eye stays still
- **Optional Guide Marks** - Subtle visual brackets at the anchor position

### Playback Control
- **Auto-play** - Optionally start reading automatically with configurable delay
- **Progress Bar** - Visual indicator for longer texts (configurable threshold, e.g., show only for >15 seconds)
- **Rewind on Resume** - Choose where to resume after pausing:
  - Continue where paused
  - Start of current sentence
  - Start of current paragraph
  - 1 or 2 sentences back
- **End-of-Text Fade** - Final word fades out smoothly to signal completion

### Multi-Monitor Support
- Displays on the same monitor where you selected text
- Window sized to 60% of that screen's dimensions

### Interface
- **System Tray** - Runs quietly in the background
- **Dark Theme** - Clean, modern dark interface with translucent rounded corners
- **Customizable Appearance** - Font size (48-120pt), text color, ORP highlight color
- **Launch on Startup** - Optional Windows startup integration
- **Persistent Settings** - All settings saved between sessions

## Installation

### Windows Installer (Recommended)
Download `SpeedReader_Setup_1.0.0.exe` from the [Releases](https://github.com/LaserAlex/SpeedReader/releases) page and run the installer.

Options during installation:
- Create desktop shortcut
- Launch on Windows startup

### From Source

**Requirements:**
- Windows 10/11
- Python 3.8+

**Setup:**
```bash
pip install PyQt5 pyperclip pynput keyboard pywin32
python speed_reader.py
```

## Usage

1. **Start the app** - It runs in the system tray (look for the blue "R" icon)
2. **Select text** - In any application (browser, Word, Notepad, PDF reader, etc.)
3. **Press the hotkey** - Default is `Alt+Shift+Z`
4. **Read** - Words appear one at a time at your configured speed

### Controls

| Key | Action |
|-----|--------|
| `Space` | Play/Pause |
| `Escape` | Dismiss window |
| Slider | Adjust WPM on the fly |
| Gear icon | Open settings |
| Click tray icon | Show/Hide window |
| Right-click tray | Settings or Exit |

### Settings

Access via the gear icon in the reader window or right-click the tray icon.

| Section | Options |
|---------|---------|
| **Hotkey** | Modifier keys (Alt+Shift, Ctrl+Shift, Ctrl+Alt) + trigger key (Z, X, A, S, C, D, Q, W) |
| **Playback** | WPM, auto-play, pause multipliers, progress bar threshold, resume behavior |
| **Appearance** | Font size, text color with presets |
| **ORP** | Enable highlight, fixed position, guide marks, highlight color |
| **System** | Launch on Windows startup |

## Building from Source

### Build Executable

1. Install build dependencies:
   ```bash
   pip install pyinstaller pillow
   ```

2. Generate the app icon:
   ```bash
   python create_icon.py
   ```

3. Build the executable:
   ```bash
   build.bat
   ```

   Or manually:
   ```bash
   pyinstaller --onefile --noconsole --name SpeedReader --icon=assets/icon.ico speed_reader.py
   ```

The executable will be created at `dist/SpeedReader.exe`.

### Build Installer

Requires [Inno Setup 6](https://jrsoftware.org/isinfo.php) to be installed.

1. Build the executable first (see above)
2. Run `build.bat` (automatically builds installer if Inno Setup is found)

Or compile manually:
```bash
"C:\Program Files (x86)\Inno Setup 6\ISCC.exe" installer.iss
```

The installer will be created at `dist/SpeedReader_Setup_1.0.0.exe`.

## License

MIT License - see [LICENSE](LICENSE) for details.
