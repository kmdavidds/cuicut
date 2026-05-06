from PyQt6.QtGui import QUndoCommand
from cuicut.models import Clip, Project, CropRect
from typing import List, Optional


class AddClipCommand(QUndoCommand):
    def __init__(self, project: Project, clip: Clip):
        super().__init__(f"Add clip {clip.source_path}")
        self.project = project
        self.clip = clip

    def redo(self):
        self.project.clips.append(self.clip)
        self.project._recalculate_timeline_positions()

    def undo(self):
        self.project.clips = [c for c in self.project.clips if c.id != self.clip.id]
        self.project._recalculate_timeline_positions()


class DeleteClipCommand(QUndoCommand):
    def __init__(self, project: Project, clip_id: str):
        super().__init__("Delete clip")
        self.project = project
        self.clip_id = clip_id
        self.clip: Optional[Clip] = None
        self.index = -1

    def redo(self):
        for i, c in enumerate(self.project.clips):
            if c.id == self.clip_id:
                self.clip = c
                self.index = i
                break
        if self.clip:
            self.project.clips.remove(self.clip)
            self.project._recalculate_timeline_positions()

    def undo(self):
        if self.clip and self.index >= 0:
            self.project.clips.insert(self.index, self.clip)
            self.project._recalculate_timeline_positions()


class TrimClipCommand(QUndoCommand):
    def __init__(self, clip: Clip, new_start: float, new_end: float):
        super().__init__("Trim clip")
        self.clip = clip
        self.old_start = clip.source_start
        self.old_end = clip.source_end
        self.new_start = new_start
        self.new_end = new_end

    def redo(self):
        self.clip.source_start = self.new_start
        self.clip.source_end = self.new_end
        self.clip.update_timeline_duration()

    def undo(self):
        self.clip.source_start = self.old_start
        self.clip.source_end = self.old_end
        self.clip.update_timeline_duration()


class MoveClipCommand(QUndoCommand):
    def __init__(self, project: Project, clip_id: str, new_timeline_start: float):
        super().__init__("Move clip")
        self.project = project
        self.clip_id = clip_id
        self.new_timeline_start = new_timeline_start
        self.old_timeline_start: Optional[float] = None

    def redo(self):
        for clip in self.project.clips:
            if clip.id == self.clip_id:
                self.old_timeline_start = clip.timeline_start
                clip.timeline_start = self.new_timeline_start
                break

    def undo(self):
        for clip in self.project.clips:
            if clip.id == self.clip_id:
                if self.old_timeline_start is not None:
                    clip.timeline_start = self.old_timeline_start
                break


class SplitClipCommand(QUndoCommand):
    def __init__(self, project: Project, clip_id: str, split_time: float):
        super().__init__("Split clip")
        self.project = project
        self.clip_id = clip_id
        self.split_time = split_time
        self.original_clip: Optional[Clip] = None
        self.clip_a: Optional[Clip] = None
        self.clip_b: Optional[Clip] = None
        self.index = -1

    def redo(self):
        for i, clip in enumerate(self.project.clips):
            if clip.id == self.clip_id:
                self.original_clip = clip
                self.index = i
                break
        
        if self.original_clip:
            import copy
            self.clip_a = copy.deepcopy(self.original_clip)
            self.clip_b = copy.deepcopy(self.original_clip)
            
            self.clip_a.id = str(__import__('uuid').uuid4())
            self.clip_a.source_end = self.split_time
            self.clip_a.update_timeline_duration()
            
            self.clip_b.id = str(__import__('uuid').uuid4())
            self.clip_b.source_start = self.split_time
            self.clip_b.update_timeline_duration()
            
            self.project.clips.remove(self.original_clip)
            self.project.clips.insert(self.index, self.clip_a)
            self.project.clips.insert(self.index + 1, self.clip_b)
            self.project._recalculate_timeline_positions()

    def undo(self):
        if self.clip_a and self.clip_b and self.original_clip:
            self.project.clips.remove(self.clip_a)
            self.project.clips.remove(self.clip_b)
            self.project.clips.insert(self.index, self.original_clip)
            self.project._recalculate_timeline_positions()


class ChangeEffectCommand(QUndoCommand):
    def __init__(self, clip: Clip, effect_name: str, new_value):
        super().__init__(f"Change {effect_name}")
        self.clip = clip
        self.effect_name = effect_name
        self.new_value = new_value
        self.old_value = clip.effects.get(effect_name)

    def redo(self):
        self.clip.effects[self.effect_name] = self.new_value
        self.clip.update_timeline_duration()

    def undo(self):
        self.clip.effects[self.effect_name] = self.old_value
        self.clip.update_timeline_duration()


class ChangeSpeedCommand(QUndoCommand):
    def __init__(self, clip: Clip, new_speed: float):
        super().__init__(f"Change speed to {new_speed}x")
        self.clip = clip
        self.new_speed = new_speed
        self.old_speed = clip.speed

    def redo(self):
        self.clip.speed = self.new_speed
        self.clip.update_timeline_duration()

    def undo(self):
        self.clip.speed = self.old_speed
        self.clip.update_timeline_duration()


class ChangeCropCommand(QUndoCommand):
    def __init__(self, clip: Clip, new_crop: Optional[CropRect]):
        super().__init__("Change crop")
        self.clip = clip
        self.new_crop = new_crop
        self.old_crop = clip.effects.get("crop")

    def redo(self):
        self.clip.effects["crop"] = self.new_crop

    def undo(self):
        self.clip.effects["crop"] = self.old_crop


class ReorderClipsCommand(QUndoCommand):
    def __init__(self, project: Project, old_order: List[str], new_order: List[str]):
        super().__init__("Reorder clips")
        self.project = project
        self.old_order = old_order
        self.new_order = new_order

    def redo(self):
        self._apply_order(self.new_order)

    def undo(self):
        self._apply_order(self.old_order)

    def _apply_order(self, order: List[str]):
        clip_map = {c.id: c for c in self.project.clips}
        self.project.clips = [clip_map[cid] for cid in order if cid in clip_map]
        self.project._recalculate_timeline_positions()
