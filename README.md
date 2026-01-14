# Speed Reader

A Windows system tray application for speed reading using RSVP (Rapid Serial Visual Presentation). Select text in any application, press a hotkey, and read at your own pace.

![Screenshot](screenshot.png)

## Features

- **Global Hotkey Capture** - Select text anywhere and press your configured hotkey (default: Alt+Shift+Z) to start reading
- **Adjustable Reading Speed** - Set your words per minute (WPM) from 100-600
- **ORP Highlighting** - Optimal Recognition Point highlighting helps your eye find the focus point of each word
- **Smart Punctuation Pauses** - Configurable pause multipliers for commas, sentence endings, and paragraphs
- **Progress Bar** - Visual progress indicator for longer texts (configurable threshold)
- **Resume Options** - Choose where to resume after pausing (continue, start of sentence, start of paragraph, etc.)
- **Auto-play** - Optionally start reading automatically when text is captured
- **Customizable Appearance** - Adjust font size, text color, and ORP highlight color
- **Dark Theme** - Clean, modern dark interface

## Installation

1. Ensure you have Python 3.8+ installed
2. Install dependencies:
   ```bash
   pip install PyQt5 pyperclip pynput keyboard
   ```
3. Run the application:
   ```bash
   python speed_reader.py
   ```

## Usage

1. **Start the app** - It runs in the system tray
2. **Select text** - In any application (browser, Word, Notepad, etc.)
3. **Press the hotkey** - Default is `Alt+Shift+Z`
4. **Read** - Text appears word by word at your configured speed

### Controls

| Key | Action |
|-----|--------|
| `Space` | Play/Pause |
| `Escape` | Hide window |
| `Left Arrow` | Previous word |
| `Right Arrow` | Next word |
| Click tray icon | Show/Hide window |
| Right-click tray | Access Settings or Exit |

### Settings

Access settings via right-click on the tray icon:

**Playback**
- Words per minute (WPM)
- Comma/sentence/paragraph pause multipliers
- Auto-play on capture with configurable delay
- Progress bar threshold (hide for short texts)
- Resume position after pause

**Hotkey**
- Choose modifier keys (Alt, Ctrl, Shift, Win combinations)
- Choose trigger key (A-Z)

**Text Appearance**
- Font size
- Text color with presets

**Focus Anchor (ORP)**
- Enable/disable ORP highlighting
- ORP highlight color with presets

## Requirements

- Windows 10/11
- Python 3.8+
- PyQt5
- pyperclip
- pynput
- keyboard

## License

MIT License - see [LICENSE](LICENSE) for details.
