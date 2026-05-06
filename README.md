# CuiCut

A minimal, fast-to-use desktop video editor supporting cutting, trimming, cropping, and basic adjustments.

## Features

- **Non-destructive editing** - Source files are never modified
- **Lossless export** - When possible, exports without re-encoding for fast cuts
- **Cut & Trim** - Mark in/out points to extract portions of videos
- **Crop** - Crop videos to custom dimensions (percentage-based)
- **Speed Change** - Adjust playback speed from 0.25x to 4x
- **Rotate & Flip** - Rotate 90°, 180°, 270° or flip horizontally/vertically
- **Simple UI** - Clean, functional interface focused on efficiency
- **Undo/Redo** - Full undo/redo support for all editing operations
- **Project Files** - Save and load projects in JSON format (.qcp)
- **Auto-save** - Automatic project backup every 30 seconds

## Requirements

- Python 3.12+
- FFmpeg (must be in PATH)

## Installation

```bash
# Clone the repository
git clone <repository-url>
cd cuicut

# Install dependencies using uv
uv sync

# Or using pip
pip install pyqt6
```

## Usage

### Running the Application

```bash
# Using uv
uv run cuicut

# Or directly
python -m cuicut.main
```

### Basic Workflow

1. **Import Media** - Click "Import Media" or drag & drop video files into the Media Bin
2. **Add to Timeline** - Imported clips automatically appear on the timeline
3. **Select & Edit** - Click a clip to select it, then:
   - Use **Mark In (I)** and **Mark Out (O)** to trim the clip
   - Use **Split (S)** to cut a clip at the playhead position
   - Adjust speed, crop, rotation in the Properties panel
4. **Preview** - Use the preview panel to play/pause and scrub through your video
5. **Export** - Click Export to render your final video

### Keyboard Shortcuts

| Shortcut | Action |
|----------|--------|
| Space | Play/Pause |
| I | Mark In |
| O | Mark Out |
| S | Split clip at playhead |
| Delete | Delete selected clip |
| Left Arrow | Step backward one frame |
| Right Arrow | Step forward one frame |
| Ctrl+Z | Undo |
| Ctrl+Y | Redo |
| Ctrl+S | Save project |
| Ctrl+O | Open project |
| Ctrl+Shift+S | Save project as |
| ? | Show keyboard shortcuts |

### Timeline Controls

- **Scroll to zoom** - Ctrl + Mouse Wheel to zoom in/out on timeline
- **Drag clips** - Click and drag to move clips on timeline
- **Trim edges** - Drag the left/right edges of a clip to trim
- **Right-click** - Context menu for delete/split options

## Project Files

CuiCut saves projects as `.qcp` files (JSON format). These contain:

- Clip references (paths to source files)
- In/out points for each clip
- Effects applied (crop, speed, rotation, flip)
- Timeline arrangement

Note: Project files reference source files by path. Moving source files will break the project.

## Export Options

### Lossless Export

Available when all clips have:
- No effects applied (crop, speed, rotation, flip)
- Same codec and resolution

Uses FFmpeg stream copy for fast, quality-preserving export.

### Re-encode Export

When effects are applied, video is re-encoded using:
- Video: H.264 (libx264) with medium preset
- Audio: AAC

## File Structure

```
cuicut/
├── src/cuicut/
│   ├── __init__.py          # Package init
│   ├── main.py              # Entry point
│   ├── main_window.py       # Main application window
│   ├── models.py            # Data models (Project, Clip, CropRect)
│   ├── timeline.py          # Timeline widget
│   ├── preview.py           # Video preview widget
│   ├── properties.py        # Properties panel
│   ├── widgets.py           # Media bin and keyboard shortcuts
│   ├── commands.py          # Undo/redo commands
│   ├── workers.py           # Background workers for FFmpeg
│   ├── export_dialog.py     # Export dialog
│   └── ffmpeg_builder.py    # FFmpeg command generation
├── tests/                   # Test files
├── pyproject.toml           # Project configuration
└── README.md                # This file
```

## Development

### Running Tests

```bash
uv run pytest
```

### Building Executable

```bash
# Install PyInstaller
uv add pyinstaller

# Build
pyinstaller --onefile --name cuicut src/cuicut/main.py
```

## Dependencies

- **PyQt6** - GUI framework
- **FFmpeg** - Video processing (external binary)

## License

MIT
