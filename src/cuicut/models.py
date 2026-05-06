from dataclasses import dataclass, field, asdict
from enum import Enum
import json
from typing import Optional
import uuid


class ClipEffect(Enum):
    NONE = 0
    CROP = 1
    SPEED = 2
    ROTATE = 3
    FLIP_H = 4
    FLIP_V = 5


@dataclass
class CropRect:
    x: int
    y: int
    w: int
    h: int

    def to_dict(self):
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict):
        return cls(**data)


@dataclass
class Clip:
    source_path: str
    source_start: float
    source_end: float
    timeline_start: float
    track: int
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    speed: float = 1.0
    effects: dict = field(default_factory=lambda: {
        "crop": None,
        "rotate": 0,
        "flip_h": False,
        "flip_v": False
    })
    duration: float = 0.0
    width: int = 0
    height: int = 0
    fps: float = 30.0
    has_audio: bool = False

    def __post_init__(self):
        self.timeline_duration = (self.source_end - self.source_start) / self.speed

    def update_timeline_duration(self):
        self.timeline_duration = (self.source_end - self.source_start) / self.speed

    def to_dict(self):
        return {
            "id": self.id,
            "source_path": self.source_path,
            "source_start": self.source_start,
            "source_end": self.source_end,
            "timeline_start": self.timeline_start,
            "track": self.track,
            "speed": self.speed,
            "effects": {
                "crop": self.effects["crop"].to_dict() if self.effects["crop"] else None,
                "rotate": self.effects["rotate"],
                "flip_h": self.effects["flip_h"],
                "flip_v": self.effects["flip_v"]
            },
            "duration": self.duration,
            "width": self.width,
            "height": self.height,
            "fps": self.fps,
            "has_audio": self.has_audio
        }

    @classmethod
    def from_dict(cls, data: dict):
        effects = data.get("effects", {})
        crop_data = effects.get("crop")
        crop = CropRect.from_dict(crop_data) if crop_data else None
        
        clip = cls(
            source_path=data["source_path"],
            source_start=data["source_start"],
            source_end=data["source_end"],
            timeline_start=data["timeline_start"],
            track=data["track"],
            speed=data.get("speed", 1.0),
            effects={
                "crop": crop,
                "rotate": effects.get("rotate", 0),
                "flip_h": effects.get("flip_h", False),
                "flip_v": effects.get("flip_v", False)
            },
            duration=data.get("duration", 0.0),
            width=data.get("width", 0),
            height=data.get("height", 0),
            fps=data.get("fps", 30.0),
            has_audio=data.get("has_audio", False)
        )
        clip.id = data.get("id", str(uuid.uuid4()))
        return clip


@dataclass
class Project:
    version: str = "1.0"
    clips: list = field(default_factory=list)
    name: str = "Untitled"

    def to_dict(self):
        return {
            "version": self.version,
            "name": self.name,
            "clips": [clip.to_dict() for clip in self.clips]
        }

    @classmethod
    def from_dict(cls, data: dict):
        project = cls(
            version=data.get("version", "1.0"),
            name=data.get("name", "Untitled"),
            clips=[Clip.from_dict(c) for c in data.get("clips", [])]
        )
        return project

    def to_json(self, path: str):
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(self.to_dict(), f, indent=2)

    @classmethod
    def from_json(cls, path: str):
        with open(path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        return cls.from_dict(data)

    def add_clip(self, clip: Clip):
        self.clips.append(clip)
        self._recalculate_timeline_positions()

    def remove_clip(self, clip_id: str):
        self.clips = [c for c in self.clips if c.id != clip_id]
        self._recalculate_timeline_positions()

    def _recalculate_timeline_positions(self):
        self.clips.sort(key=lambda c: c.timeline_start)
        current_time = 0.0
        for clip in self.clips:
            clip.timeline_start = current_time
            clip.update_timeline_duration()
            current_time += clip.timeline_duration
