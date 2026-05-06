from PyQt6.QtCore import QObject, QProcess, pyqtSignal, QThread
from PyQt6.QtGui import QImage
import json
import re
from typing import Optional


class FileInfoWorker(QObject):
    finished = pyqtSignal(dict)
    error = pyqtSignal(str)

    def __init__(self, file_path: str, ffmpeg_path: str = "ffmpeg"):
        super().__init__()
        self.file_path = file_path
        self.ffmpeg_path = ffmpeg_path
        self.ffprobe_path = ffmpeg_path.replace("ffmpeg", "ffprobe")

    def run(self):
        process = QProcess()
        args = [
            "-v", "quiet",
            "-print_format", "json",
            "-show_format",
            "-show_streams",
            self.file_path
        ]
        process.start(self.ffprobe_path, args)
        if not process.waitForFinished(10000):
            self.error.emit("FFprobe timeout")
            return
        
        output = process.readAllStandardOutput().data().decode('utf-8')
        try:
            data = json.loads(output)
            result = self._parse_probe_data(data)
            self.finished.emit(result)
        except json.JSONDecodeError as e:
            self.error.emit(f"Failed to parse ffprobe output: {e}")

    def _parse_probe_data(self, data: dict) -> dict:
        result = {
            "duration": 0.0,
            "width": 0,
            "height": 0,
            "fps": 30.0,
            "has_audio": False,
            "codec": ""
        }
        
        format_info = data.get("format", {})
        result["duration"] = float(format_info.get("duration", 0))
        
        for stream in data.get("streams", []):
            if stream.get("codec_type") == "video":
                result["width"] = stream.get("width", 0)
                result["height"] = stream.get("height", 0)
                result["codec"] = stream.get("codec_name", "")
                
                fps_str = stream.get("r_frame_rate", "30/1")
                if "/" in fps_str:
                    num, den = fps_str.split("/")
                    result["fps"] = float(num) / float(den) if float(den) > 0 else 30.0
                else:
                    result["fps"] = float(fps_str)
                    
            elif stream.get("codec_type") == "audio":
                result["has_audio"] = True
                
        return result


class ThumbnailWorker(QObject):
    thumbnail_ready = pyqtSignal(QImage, str, float)
    error = pyqtSignal(str)

    def __init__(self, file_path: str, time_seconds: float, clip_id: str, ffmpeg_path: str = "ffmpeg"):
        super().__init__()
        self.file_path = file_path
        self.time_seconds = time_seconds
        self.clip_id = clip_id
        self.ffmpeg_path = ffmpeg_path

    def run(self):
        process = QProcess()
        args = [
            "-ss", str(self.time_seconds),
            "-i", self.file_path,
            "-vframes", "1",
            "-f", "image2pipe",
            "-vcodec", "ppm",
            "pipe:1"
        ]
        process.start(self.ffmpeg_path, args)
        if not process.waitForFinished(10000):
            self.error.emit("Thumbnail timeout")
            return
        
        data = process.readAllStandardOutput().data()
        if len(data) == 0:
            self.error.emit("No thumbnail data")
            return
            
        image = self._parse_ppm(data)
        if image:
            self.thumbnail_ready.emit(image, self.clip_id, self.time_seconds)
        else:
            self.error.emit("Failed to parse PPM data")

    def _parse_ppm(self, data: bytes) -> Optional[QImage]:
        try:
            header_end = data.find(b"\n", data.find(b"\n") + 1) + 1
            header = data[:header_end].decode('ascii')
            parts = header.strip().split()
            
            if parts[0] != "P6":
                return None
                
            width = int(parts[1])
            height = int(parts[2])
            pixel_data = data[header_end:]
            
            image = QImage(pixel_data, width, height, 3 * width, QImage.Format.Format_RGB888)
            return image.copy()
        except Exception:
            return None


class ExportWorker(QObject):
    progress = pyqtSignal(float, str)
    finished = pyqtSignal(bool, str)
    error = pyqtSignal(str)

    def __init__(self, ffmpeg_path: str = "ffmpeg"):
        super().__init__()
        self.ffmpeg_path = ffmpeg_path
        self.process: Optional[QProcess] = None
        self.total_duration = 0.0

    def run_lossless(self, concat_file: str, output_path: str):
        args = [
            "-f", "concat",
            "-safe", "0",
            "-i", concat_file,
            "-c", "copy",
            "-y",
            output_path
        ]
        self._run_ffmpeg(args, 0)

    def run_reencode(self, filter_complex: str, inputs: list, output_path: str, total_duration: float):
        self.total_duration = total_duration
        args = []
        for inp in inputs:
            args.extend(["-i", inp])
        args.extend([
            "-filter_complex", filter_complex,
            "-map", "[outv]",
            "-map", "[outa]",
            "-c:v", "libx264",
            "-preset", "medium",
            "-c:a", "aac",
            "-y",
            output_path
        ])
        self._run_ffmpeg(args, total_duration)

    def _run_ffmpeg(self, args: list, total_duration: float):
        self.total_duration = total_duration
        self.process = QProcess()
        self.process.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        self.process.readyReadStandardError.connect(self._read_progress)
        self.process.readyReadStandardOutput.connect(self._read_progress)
        
        full_args = [self.ffmpeg_path] + args
        self.process.start(self.ffmpeg_path, args)
        
        if not self.process.waitForFinished(300000):
            self.error.emit("Export timeout")
            self.finished.emit(False, "Export timeout")
            return
            
        if self.process.exitCode() == 0:
            self.finished.emit(True, "Export completed successfully")
        else:
            error_output = self.process.readAllStandardError().data().decode('utf-8')
            self.finished.emit(False, error_output)

    def _read_progress(self):
        if not self.process:
            return
        output = self.process.readAllStandardOutput().data().decode('utf-8')
        for line in output.split('\n'):
            match = re.search(r"time=(\d+):(\d+):(\d+\.?\d*)", line)
            if match:
                hours = float(match.group(1))
                minutes = float(match.group(2))
                seconds = float(match.group(3))
                current_time = hours * 3600 + minutes * 60 + seconds
                
                if self.total_duration > 0:
                    progress = (current_time / self.total_duration) * 100
                    self.progress.emit(progress, f"{current_time:.1f}s / {self.total_duration:.1f}s")

    def cancel(self):
        if self.process:
            self.process.kill()
            self.process.waitForFinished(1000)
