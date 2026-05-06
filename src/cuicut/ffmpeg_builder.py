from cuicut.models import Clip, Project
import os
import tempfile


class FFmpegCommandBuilder:
    def __init__(self, ffmpeg_path: str = "ffmpeg"):
        self.ffmpeg_path = ffmpeg_path

    def build_concat_file(self, project: Project) -> tuple[str, str]:
        fd, path = tempfile.mkstemp(suffix=".txt", text=True)
        with os.fdopen(fd, 'w') as f:
            for clip in project.clips:
                f.write(f"file '{clip.source_path}'\n")
                f.write(f"inpoint {clip.source_start}\n")
                f.write(f"outpoint {clip.source_end}\n")
        return path, ""

    def build_filter_complex(self, project: Project) -> tuple[str, list, float]:
        video_chains = []
        audio_chains = []
        inputs = []
        total_duration = 0.0
        
        for i, clip in enumerate(project.clips):
            inputs.append(clip.source_path)
            clip_duration = clip.source_end - clip.source_start
            total_duration += clip_duration / clip.speed
            
            v_chain = f"[{i}:v]trim=start={clip.source_start}:end={clip.source_end},setpts=PTS-STARTPTS"
            a_chain = f"[{i}:a]atrim=start={clip.source_start}:end={clip.source_end},asetpts=PTS-STARTPTS"
            
            if clip.effects.get("crop"):
                crop = clip.effects["crop"]
                v_chain += f",crop=iw*{crop.w}/100:ih*{crop.h}/100:iw*{crop.x}/100:ih*{crop.y}/100"
            
            rotate = clip.effects.get("rotate", 0)
            if rotate == 90:
                v_chain += ",transpose=1"
            elif rotate == 180:
                v_chain += ",transpose=1,transpose=1"
            elif rotate == 270:
                v_chain += ",transpose=2"
            
            if clip.effects.get("flip_h"):
                v_chain += ",hflip"
            if clip.effects.get("flip_v"):
                v_chain += ",vflip"
            
            if clip.speed != 1.0:
                v_chain += f",setpts={1/clip.speed}*PTS"
                
                tempo_filters = []
                remaining_speed = clip.speed
                while remaining_speed > 2.0:
                    tempo_filters.append("atempo=2.0")
                    remaining_speed /= 2.0
                if remaining_speed != 1.0:
                    tempo_filters.append(f"atempo={remaining_speed}")
                a_chain += "," + ",".join(tempo_filters)
            
            v_chain += f"[v{i}]"
            a_chain += f"[a{i}]"
            
            video_chains.append(v_chain)
            audio_chains.append(a_chain)
        
        concat_v = "".join([f"[v{i}]" for i in range(len(project.clips))])
        concat_a = "".join([f"[a{i}]" for i in range(len(project.clips))])
        
        filter_complex = ";".join(video_chains + audio_chains)
        filter_complex += f";{concat_v}concat=n={len(project.clips)}:v=1:a=0[outv]"
        filter_complex += f";{concat_a}concat=n={len(project.clips)}:v=0:a=1[outa]"
        
        return filter_complex, inputs, total_duration

    def can_export_lossless(self, project: Project) -> bool:
        if not project.clips:
            return False
        
        for clip in project.clips:
            if clip.effects.get("crop"):
                return False
            if clip.effects.get("rotate", 0) != 0:
                return False
            if clip.effects.get("flip_h") or clip.effects.get("flip_v"):
                return False
            if clip.speed != 1.0:
                return False
        
        codecs = set()
        resolutions = set()
        for clip in project.clips:
            codecs.add(clip.codec if hasattr(clip, 'codec') else "")
            resolutions.add((clip.width, clip.height))
        
        return len(codecs) <= 1 and len(resolutions) <= 1

    def build_snapshot_command(self, file_path: str, time_seconds: float, output_path: str) -> list:
        return [
            self.ffmpeg_path,
            "-ss", str(time_seconds),
            "-i", file_path,
            "-vframes", "1",
            "-y",
            output_path
        ]

    def build_waveform_command(self, file_path: str, output_path: str, width: int = 800, height: int = 60) -> list:
        return [
            self.ffmpeg_path,
            "-i", file_path,
            "-filter_complex", f"showwavespic=s={width}x{height}:colors=white",
            "-frames:v", "1",
            "-y",
            output_path
        ]
