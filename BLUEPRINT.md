# Project Blueprint

## 1. Project Overview
- **Name:** CuiCut
- **Goal:** A minimal, fast-to-use desktop video editor supporting cutting, trimming, cropping, and basic adjustments.
- **Characteristics:**
  - Non-desctructive editing (source files never touched)
  - Lossless export when possible, re-encode when crop/effects are applied
  - Simple, functional UI (not currently focused on visual polish)
  - Single-file binary distribution with bundled FFmpeg and VLC

## 2. Core Technology Stack
- **Language:** Python 3.11+
- **Package Manager:** uv
- **GUI Framework:** PyQt6 (or PySide6 – interchangeable)
- **Video Playback Backend:** `QMediaPlayer` for normal playback (Option A), supplemented by FFmpeg for frame-exact stills
- **Timeline UI:** Custom `QWidget` with `paintEvent`
- **Data Model:** Python `dataclass` in a flat list
- **Persistence:** JSON project files
- **Concurrency:** Qt's `QThread` + worker objects + signals/slots
- **FFmpeg Integration:** `QProcess` (wrapping the CLI)
- **Packaging:** PyInstaller, bundling FFmpeg and VLC binaries into a single executable folder (or single file with extraction)
- **Testing:** Minimal pytest for core logic (timeline math, FFmpeg command generation)

## 3. Dependencies & Licenses
| Library           | Version  | Purpose                                   | License Note                     |
|-------------------|----------|-------------------------------------------|----------------------------------|
| Python            | 3.11+    | Runtime                                   | PSF                              |
| PyQt6             | >=6.5    | GUI widgets and multimedia support        | GPLv3 / commercial               |
| FFmpeg (binary)   | static   | Video processing, encoding, frame extract | LGPL/GPL depending on build      |
| VLC (optional)    | 3.0+     | For alternative player (not used now)     | GPL (if bundled, but not used)   |
| PyInstaller       | 5.x      | Packaging                                  | MIT                              |
| pytest            | 7.x      | Testing                                    | MIT                              |
| pytest-qt         | 4.x      | Qt UI testing                              | MIT                              |

**Decision:** Bundle only FFmpeg binary; rely on system-installed codecs for playback via QMediaPlayer.

## 4. Application Architecture

### 4.1 High-Level Components
```
MainWindow
├── MediaBin (QDockWidget)
│   ├── QListWidget of imported files
│   └── Drag & drop support
├── PreviewPanel
│   ├── QVideoWidget (for QMediaPlayer)
│   ├── Overlay QLabel for exact frame (fallback still)
│   └── Playback controls (Play/Pause, Step Forward/Backward)
├── TimelineWidget (Custom QWidget)
│   ├── Clip rectangles with thumbnails
│   ├── Playhead cursor
│   ├── In/Out markers
│   └── Zoomable (horizontal scale)
├── PropertiesPanel (QDockWidget)
│   ├── Crop coordinates input (if not drawn)
│   ├── Clip speed, rotate/flip buttons
├── ExportDialog (QDialog)
│   ├── Lossless vs. Re-encode toggle
│   ├── Format options, progress bar
└── StatusBar
    └── Show current timecode, selected clip info
```

### 4.2 Data Model (Project)
```python
from dataclasses import dataclass, field
from enum import Enum
import json

class ClipEffect(Enum):
    NONE = 0
    CROP = 1
    SPEED = 2
    ROTATE = 3
    FLIP_H = 4
    FLIP_V = 5

@dataclass
class CropRect:
    x: int   # percentage of width (0-100)
    y: int
    w: int
    h: int

@dataclass
class Clip:
    source_path: str
    source_start: float   # original file start time in seconds
    source_end: float     # original file end time
    timeline_start: float # position on timeline (for multi-track, kept 0 for single track)
    track: int            # always 0 for now
    speed: float = 1.0    # 1.0 = normal
    effects: dict = field(default_factory=lambda: {
        "crop": None,      # CropRect or None
        "rotate": 0,        # degrees (0,90,180,270)
        "flip_h": False,
        "flip_v": False
    })

@dataclass
class Project:
    version: str = "1.0"
    clips: list[Clip] = field(default_factory=list)
```

JSON format (example):
```json
{
  "version": "1.0",
  "clips": [
    {
      "source_path": "C:/videos/clip1.mp4",
      "source_start": 10.5,
      "source_end": 25.3,
      "timeline_start": 0.0,
      "track": 0,
      "speed": 1.0,
      "effects": {
        "crop": {"x": 10, "y": 10, "w": 80, "h": 80},
        "rotate": 0,
        "flip_h": false,
        "flip_v": false
      }
    }
  ]
}
```

### 4.3 Undo/Redo (Command Pattern)
Each editing action is a `QUndoCommand` subclass:
- `AddClipCommand`
- `DeleteClipCommand`
- `TrimClipCommand` (stores old in/out)
- `MoveClipCommand`
- `SplitClipCommand`
- `ChangeEffectCommand` (crop, speed, rotate, flip)
- `ReorderClipsCommand`

Qt's `QUndoStack` is owned by the `Project` (or a controller) and exposed to the UI via `QUndoView` (optional) and `QAction` for undo/redo.

### 4.4 Threading Model
- **UI Thread:** All widget painting, signal handling.
- **QThread Workers:**
  - `ThumbnailWorker`: Emits `thumbnail_ready(QImage, clip_id, time)` after running `ffmpeg -ss ... -vframes 1`.
  - `ExportWorker`: Wraps `QProcess` execution, reads stderr to emit progress.
  - `FileInfoWorker`: Probes new files with `ffprobe` upon import.

Communicate via signals: `QObject` with signals, moved to threads using `moveToThread`.

## 5. Detailed Feature Implementation

### 5.1 Import & Media Bin
- **Drag & drop:** Accept file drops on media bin list widget (`setAcceptDrops(True)`, handle `dragEnterEvent`/`dropEvent`).
- **File dialog:** `QFileDialog.getOpenFileNames` with video filter (`*.mp4 *.mov *.mkv *.avi *.webm`).
- **Info retrieval:** Use `QProcess` to run `ffprobe -v quiet -print_format json -show_format -show_streams <file>`. Parse JSON to get duration, codec, resolution.
- **Thumbnail:** Generate a single preview thumbnail for the bin via FFmpeg (first frame, small size).

### 5.2 Timeline Widget
Custom widget inheriting `QWidget`.
- **Coordinate system:** 
  - Horizontal: pixels per second (zoom level). Default: 100px/s, zoom range 10-500px/s.
  - Vertical: track height ~60px per clip.
- **Drawing:**
  - `paintEvent` iterates over clips, draws rounded rectangles with text (file name).
  - Inside each clip rectangle, draw cached thumbnails as `QImage` every few seconds.
  - Draw red/green in/out markers as vertical lines.
  - Draw playhead (yellow line) at current time.
- **Interaction (mouse events):**
  - `mousePressEvent`: Determine click target (clip, in/out marker, empty area).
  - Drag clip to move (update `timeline_start`), drag in/out markers to trim.
  - Double-click split: if playhead over a clip, insert split.
  - Rubber band selection for multiple clips (optional).
- **Thumbnail caching**:
  - For each clip, generate thumbnails at intervals (e.g., every 2 seconds) using `ThumbnailWorker`.
  - Store as `dict[clip_id, dict[time_seconds, QImage]]` in memory; limit cache to 200 thumbnails total.
- **Zoom:** Ctrl+scroll wheel changes `pixels_per_second`, update `minimumSizeHint` for horizontal scrolling.

### 5.3 Preview & Playback
- **Playback control:**
  - Use `QMediaPlayer` with `QVideoWidget`.
  - Set source: `player.setSource(QUrl.fromLocalFile(clip.source_path))`.
  - **Seeking:** When user drags timeline or clicks, `player.setPosition(time_ms)`. But `QMediaPlayer` seeks to nearest keyframe, not exact frame. So when playback is paused, we trigger a **frame grab**.
- **Frame-exact display when paused:**
  - Connect `player.positionChanged` and `player.stateChanged`. When `state == QMediaPlayer.PausedState`, spawn a one-shot FFmpeg process:
    ```
    ffmpeg -ss <time> -i <file> -vframes 1 -f image2pipe -vcodec ppm pipe:1
    ```
    Read PPM data, convert to `QImage`, show in an overlay `QLabel` positioned exactly over the `QVideoWidget` (or swap visibility).  
    Use `QProcess` with `QThread` to avoid blocking UI.
  - Show the exact frame for precise trimming.
- **Frame step:** Forward/backward buttons that adjust playhead by `1/fps` seconds (get fps from file info), seek, and trigger frame grab.
- **In/Out shortcuts:** `I` sets in-point at playhead, `O` sets out-point for selected clip (or global selection).

### 5.4 Trimming & Splitting
- **Trimming:** Dragging in/out markers updates `clip.source_start`/`source_end`. Undoable.
- **Splitting:** At playhead position, if a clip is selected, create two new clips:
  - Clip A: original source_start .. split_time
  - Clip B: split_time .. original source_end
  - Replace original with these two.
- **Keyboard:** `S` to split selected clip at playhead.

### 5.5 Spatial Crop
- **UI for defining crop:**
  - While paused, user can draw a rectangle directly on the preview (overlay a transparent `QWidget` with mouse event handling). Or use a dialog with numeric inputs for x,y,w,h as percentages.
  - Draw rectangle: click and drag to create rubber band, adjust handles later.
- **Storage:** Crop stored as `CropRect` (percentages relative to video resolution). That way crop remains valid if source resolution changes (re-import).
- **Export application:** The crop is applied only during export, not in preview (to keep preview smooth and simple). Export filter: `crop=w=iw*{w}%:h=ih*{h}%:x=iw*{x}%:y=ih*{y}%` (converting percentages to actual pixels by multiplying by input width/height). Note: FFmpeg's `crop` filter expects pixel values, so we need `iw*0.1` etc. Actually we can use `crop=iw*{x}/100:ih*{y}/100:iw*{w}/100:ih*{h}/100`? Better to compute pixel values during export using source resolution. We'll parse video resolution from file info and compute absolute crop values before building export command.

### 5.6 Speed Change
- **UI:** Slider or spinbox in properties panel, range 0.25x to 4x (or more). Set on selected clip.
- **Export:** Apply `setpts` filter for video and `atempo` for audio.
  - Video: `setpts={1/speed}*PTS`
  - Audio (if present): `atempo={speed}`; chain multiple atempo if speed >2 (e.g., 4x: `atempo=2,atempo=2`).
  - FFmpeg filter complex: `[0:v]setpts=0.5*PTS[v];[0:a]atempo=2.0[a]` (example for 2x). Must handle mapping when speed is 1 (skip filter).
- **Note:** Changing speed changes clip duration visually in timeline; adjust `clip.source_start`/`source_end` to represent "virtual" duration? Better to keep source times fixed and treat speed as a playback/export factor. Timeline length of clip should scale: visual width = `(source_end - source_start) / speed * pixels_per_second`. This gives accurate visual representation.

### 5.7 Rotate / Flip
- **Rotate:** 90°, 180°, 270° via `transpose` filter (or `rotate`). 90° clockwise: `transpose=1`; 90° CCW: `transpose=2`; 180°: `transpose=2,transpose=2` or `vflip,hflip`.
- **Flip:** `hflip` and `vflip` filters.
- **UI:** Group of QPushButtons (icons or text) in properties panel.
- **Export:** Add filters to the chain, order: crop -> transpose/flip -> setpts. Careful with rotation affecting crop coordinate system. Apply crop before rotation to avoid confusion for users (most intuitive: crop then rotate). Filter order matters: `crop,transpose` will crop original then rotate the cropped area.

### 5.8 Snapshot (Export Current Frame)
- **Feature:** When paused, "Snapshot" button in Edit menu or toolbar saves the currently displayed frame-exact still as a PNG file.
- **Implementation:** Since we already grabbed the exact frame image for preview when paused, just capture that `QImage` (or re-run FFmpeg to get high quality) and save via `QImage.save(...)`.
- Can prompt for filename via `QFileDialog.getSaveFileName`.

### 5.9 Audio Waveform
- **Purpose:** Show waveform on timeline for clips that have audio, so user can see where sound is.
- **Generation:** Use FFmpeg to generate waveform image per clip:
  ```
  ffmpeg -i input -filter_complex "compand,showwavespic=s=WxH:colors=white" -frames:v 1 -vcodec png waveform.png
  ```
  Run once on import/selection, cache the `QPixmap`, and paint beneath the clip rectangle in timeline.
- **Display:** When drawing clip, if audio stream exists, draw the waveform at the bottom half of the clip rect, scaled to clip width.
- Fallback: skip if no audio.

### 5.10 Export Pipeline
- **Two modes:**
  1. **Lossless (stream copy):** Uses concat demuxer without re-encoding. Cannot apply any filters (crop, speed, rotate, etc.). The timeline must be a single segment per clip? The concat demuxer with inpoint/outpoint works only if all clips have compatible codecs and no effects. For simple cuts, create a concat file list with in/out points, run `ffmpeg -f concat -i list.txt -c copy output.mp4`.
  2. **Re-encode (filter-based):** When any effect is used, or if format change requested. Build a complex filtergraph:
     - For each clip, create a chain of filters (crop, transpose, hflip, setpts).
     - Trim using `trim` filter, then concatenate all processed clips using `concat` filter.
     - Audio similarly processed (atempo, atrim) and concat.
     - Map outputs to final file.
     - Allow user to choose codec, bitrate, resolution (by scaling? simple scaling not in scope yet).
- **Progress monitoring:** `QProcess` `readyReadStandardError` signal, parse `time=` line, calculate percentage of total duration, update progress bar. Estimate remaining time using elapsed time and progress.

### 5.11 Simple Project Management
- **Save/Open:** Standard `QFileDialog` for JSON files (extension `.qcp`). Save writes `Project` dataclass to JSON. Open loads and validates.
- **Auto-save:** A timer (30 sec) that saves to a temporary file (e.g., `~/.quickcut/autosave.qcp`). On startup, check if autosave exists and is newer than the last saved project; prompt recovery.
- **Recent files:** Store last 5 paths in `QSettings`.

### 5.12 Keyboard Shortcut Cheat Sheet
- Show a non-modal dialog (or a dock) that lists all shortcuts. Construct from a dictionary, allow user to reference. Can be toggled with `?` key.
- Shortcuts list:
  - Space: Play/Pause
  - I: Mark In
  - O: Mark Out
  - E: Export selection (in/out range)
  - S: Split clip at playhead
  - Delete: Remove selected clip
  - Ctrl+Z: Undo
  - Ctrl+Y: Redo
  - Ctrl+S: Save
  - Ctrl+O: Open
  - Arrow Left/Right: Frame step backward/forward
  - J/K/L: Shuttle (optional, but nice)
  - `?`: Show shortcuts

## 6. UI Layout & Widgets (Detailed)

```
MainWindow (QMainWindow)
├── CentralWidget (QSplitter horizontal)
│   ├── Left: PreviewPanel (QVBoxLayout)
│   │   ├── QVideoWidget (with overlaid QLabel for frame grab)
│   │   └── PlaybackControls (QHBoxLayout: Play, Step back, Step forward, Timecode label)
│   ├── Right: Timeline + MediaBin (QVBoxLayout)
│       ├── MediaBin (QDockWidget maybe here or left)
│       └── TimelineContainer (QScrollArea with TimelineWidget)
├── PropertiesDock (QDockWidget)
│   ├── Crop group (QSpinBox x4 or "Draw crop" button)
│   ├── Speed (QDoubleSpinBox)
│   ├── Rotate (QComboBox: 0°,90°,180°,270°)
│   ├── Flip H / Flip V (QCheckBox)
│   └── Duration readout
├── MenuBar
│   ├── File: New, Open, Save, Save As, Export, Exit
│   ├── Edit: Undo, Redo, Delete, Select All, Split
│   ├── View: Toggle Media Bin, Properties, Shortcuts
│   └── Help: About
└── ToolBar
    ├── Play/Pause, Split, Undo, Redo, Export, Snapshot
```

## 7. Building the Export Command

### 7.1 Detect if Lossless Possible
- Check all clips: no effects, all same codec & resolution (or we can still concat if codecs match). If any effect present, force re-encode.
- If lossless possible, generate concat list:
  ```
  file '/path/to/clip1.mp4'
  inpoint 10.5
  outpoint 25.3
  file '/path/to/clip2.mp4'
  ...
  ```
  Write to temp file, run: `ffmpeg -f concat -safe 0 -i list.txt -c copy output.mp4`

### 7.2 Re-encode (with effects)
- Use filter_complex. For each clip, build filter chain string.
- Example for clip with crop, rotate, speed:
  ```
  [0:v]trim=start=10.5:end=25.3,setpts=PTS-STARTPTS,crop=...,transpose=1,setpts=0.5*PTS[v0];
  [0:a]atrim=start=10.5:end=25.3,asetpts=PTS-STARTPTS,atempo=2.0[a0]
  ```
  Then concatenate:
  ```
  [v0][v1]...concat=n=N:v=1:a=0[outv];
  [a0][a1]...concat=n=N:v=0:a=1[outa]
  ```
- Need to carefully assign pad labels, ensure same codec on all outputs. This gets complex; consider using `ffmpeg-python` just for building graphs? No, we decided raw subprocess. We'll build the filtergraph string manually. Start simple: support only one track, no video transitions. It's manageable.

### 7.3 Progress Parsing Regex
- FFmpeg stderr line: `time=00:00:10.50 bitrate=...`
- Use regex: `r"time=(\d+):(\d+):(\d+\.\d+)"` → convert to seconds.
- Report `progress = current_time / total_duration * 100`.

## 8. Packaging (PyInstaller)

- **Single executable folder** approach: Use `--onedir` (since FFmpeg is large, one-file extraction is slow). Distribute a zip.
- **Spec file modifications:**
  - Add `datas` to include FFmpeg binaries (`ffmpeg.exe` on Windows, `ffmpeg` on Linux/Mac) in the bundle root.
  - On Windows, also include any required DLLs (e.g., from static build, none needed).
  - Set `icon` to application icon.
- **Entry point:** A minimal Python script that calls `main()`.
- **Cross-platform:**
  - Windows: `ffmpeg.exe` from gyan.dev (or BtbN).
  - macOS: static build from evermeet.cx or homebrew.
  - Linux: recommend system FFmpeg, but fallback to bundled static.
- **Post-build:** Run a simple script to copy FFmpeg into dist folder.

## 9. Testing Strategy (Minimal)

- **Unit tests (pytest):**
  - `test_project_model.py`: Test JSON serialization/deserialization, clip addition/deletion, undo/redo stack logic (store commands, check undo state).
  - `test_ffmpeg_command.py`: Test generation of concat list and filtergraph strings for simple scenarios (no effect, crop, speed). Verify output string matches expected pattern.
  - `test_timeline_math.py`: Test trimming, splitting, speed-duration computation.
- **Integration test (pytest-qt):**
  - Launch `MainWindow`, load a test video, perform a split, undo it, check clip count. (Requires a real FFmpeg in PATH or bundled during test.)
- **Manual test checklist:** Playback, crop, export, snapshot.

## 10. Additional “Tiny” Implementation Details

- **Frame grab PPM conversion:** When FFmpeg outputs to pipe with `-f image2pipe -vcodec ppm`, the data is binary PPM (P6). To parse: read header until `\n255\n` or similar, then raw RGB bytes. Use `QImage(bytes, width, height, QImage.Format_RGB888)`. Efficient and reliable.
- **Thumbnail cache size:** Use an `OrderedDict` with max 200 entries; when exceeding, pop oldest.
- **Timeline redraw optimization:** Only redraw when necessary. Use `update()` on a limited rect if possible.
- **QMediaPlayer seeking hack:** When user drags playhead, we temporarily disconnect position change signal to avoid feedback loop. Set position, then trigger a frame grab. The video widget continues showing last keyframe until player catches up; overlay shows exact frame.
- **Handling of missing source files:** On project load, check if files exist; if not, mark clip with a warning icon and skip in export.
- **Undo of crop drawing:** Since the crop rectangle is drawn interactively, each mouse release generates a single undoable command.

## 11. Potential Pitfalls & Resolutions
1. **QMediaPlayer codec limitations on Linux (GStreamer).** If users report playback issues, provide an option to download codecs or fall back to VLC (python-vlc) as a plug-in backend. This can be added later without rewriting UI.
2. **FFmpeg concat demuxer with in-point may cut at keyframe only if using `-c copy`.** For exact frame cuts, re-encode is required. Accept this limitation; document that lossless cuts may start a few frames early.
3. **Thread safety with QVideoWidget.** Only interact with QMediaPlayer from main thread. Use signals for all cross-thread communication.
4. **Large project performance:** Hundreds of clips could slow down timeline painting. Keep clip list sorted, use QPixmap caching for thumbnails, and draw only visible clips.

## 12. Future Enhancements (Out of Scope for V1)
- Multi-track timeline
- Transitions (fade, crossfade)
- Text/watermark overlay
- Audio mixing & volume control
- Advanced color grading