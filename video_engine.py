"""
video_engine.py — Merge audio + background video/color into a final 9:16 short.

Uses moviepy to composite the video, looping short clips to match
the audio duration, supporting solid RGB color clips and fallback rendering,
and exporting a ready-to-upload MP4.
"""

import logging
from pathlib import Path

from moviepy import (
    AudioFileClip,
    VideoFileClip,
    ColorClip,
    concatenate_videoclips,
    vfx,
)

from config import (
    VIDEO_WIDTH,
    VIDEO_HEIGHT,
    VIDEO_FPS,
    FINAL_DIR,
    DEFAULT_BACKGROUND_RGB,
    parse_rgb_color,
)

logger = logging.getLogger(__name__)


def create_fallback_color_clip(
    duration: float,
    color_val: tuple[int, int, int] | str | None = None
) -> ColorClip:
    """
    Create a solid ColorClip with validated RGB color values.
    """
    rgb_color = parse_rgb_color(color_val, DEFAULT_BACKGROUND_RGB)
    logger.info("Creating solid RGB background clip: color=%s, duration=%.1fs", rgb_color, duration)
    return ColorClip(size=(VIDEO_WIDTH, VIDEO_HEIGHT), color=rgb_color, duration=max(0.1, duration))


def render_final_video(
    audio_path: str | Path,
    video_source: str | Path | list[dict],
    output_path: str | Path | None = None,
    background_rgb: tuple[int, int, int] | str | None = None,
) -> str:
    """
    Composite *audio_path* over *video_source* into a final 1080x1920 MP4.
    
    *video_source* can be:
    - A single path to an MP4.
    - A list of dicts like [{"path": "...", "duration": 5.0}, ...].
    *background_rgb* can be a tuple, hex string, or color name for fallback clips.
    """
    audio_path = Path(audio_path)
    if not audio_path.is_file():
        raise FileNotFoundError(f"Audio file not found: {audio_path}")

    bg_rgb = parse_rgb_color(background_rgb, DEFAULT_BACKGROUND_RGB)

    if output_path is None:
        output_path = FINAL_DIR / "final_video.mp4"
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    audio_clip = None
    clips_to_close = []

    try:
        logger.info("Loading audio: %s", audio_path.name)
        audio_clip = AudioFileClip(str(audio_path))
        audio_duration = audio_clip.duration

        video_clips = []

        if isinstance(video_source, (str, Path)):
            # Single video / color mode
            clip = _prepare_clip(video_source, audio_duration, fallback_rgb=bg_rgb)
            video_clips.append(clip)
        elif isinstance(video_source, list) and video_source:
            # Multi-clip mode
            for item in video_source:
                clip_path = item.get("path")
                clip_duration = item.get("duration", 5.0)
                clip = _prepare_clip(clip_path, clip_duration, fallback_rgb=bg_rgb)
                video_clips.append(clip)
        else:
            # Fallback to single RGB color clip if video_source is empty or invalid
            logger.warning("Empty video source provided. Generating RGB color background clip.")
            clip = create_fallback_color_clip(audio_duration, bg_rgb)
            video_clips.append(clip)

        clips_to_close.extend(video_clips)

        # Stitch clips together
        logger.info("Stitching %d clip(s)...", len(video_clips))
        final_video = concatenate_videoclips(video_clips, method="compose")
        
        # Ensure it matches audio duration exactly (trim/loop last bit if needed)
        if final_video.duration > audio_duration:
            final_video = final_video.subclipped(0, audio_duration)
        elif final_video.duration < audio_duration:
            final_video = final_video.with_effects([vfx.Loop(duration=audio_duration)])

        final_clip = final_video.with_audio(audio_clip)
        
        logger.info("Rendering final video (RGB mode) → %s", output_path.name)
        final_clip.write_videofile(
            str(output_path),
            fps=VIDEO_FPS,
            codec="libx264",
            audio_codec="aac",
            preset="medium",
            threads=4,
            logger=None,
        )

        final_path = str(output_path.resolve())
        # Close explicitly before returning
        final_clip.close()
        final_video.close()

        return final_path

    except Exception as exc:
        logger.error("Video rendering failed: %s", exc)
        raise
    finally:
        if audio_clip:
            try:
                audio_clip.close()
            except Exception:
                pass
        for clip in clips_to_close:
            try:
                clip.close()
            except Exception:
                pass

    return ""


def _prepare_clip(
    path: str | Path | None,
    target_duration: float,
    fallback_rgb: tuple[int, int, int] = DEFAULT_BACKGROUND_RGB
):
    """Load, resize, and loop/trim a clip to match target duration, falling back to RGB ColorClip on error."""
    if not path or not Path(path).is_file():
        logger.warning("Clip path missing or invalid (%s). Using fallback RGB ColorClip.", path)
        return create_fallback_color_clip(target_duration, fallback_rgb)

    try:
        clip = VideoFileClip(str(path))

        # 1. Loop if shorter than target
        if clip.duration < target_duration:
            clip = clip.with_effects([vfx.Loop(duration=target_duration)])

        # 2. Trim to target
        clip = clip.subclipped(0, target_duration)

        # 3. Resize and crop (Cover strategy: ensure 1080x1920 is fully filled)
        w, h = clip.w, clip.h
        target_ratio = VIDEO_WIDTH / VIDEO_HEIGHT
        current_ratio = w / h

        if current_ratio > target_ratio:
            clip = clip.resized(height=VIDEO_HEIGHT)
        else:
            clip = clip.resized(width=VIDEO_WIDTH)

        # Recalculate dimensions after resize
        w, h = clip.w, clip.h

        # Center crop to exactly 1080x1920
        x_center = w / 2
        y_center = h / 2

        clip = clip.cropped(
            x1=x_center - VIDEO_WIDTH / 2,
            y1=y_center - VIDEO_HEIGHT / 2,
            x2=x_center + VIDEO_WIDTH / 2,
            y2=y_center + VIDEO_HEIGHT / 2,
        )

        return clip
    except Exception as exc:
        logger.warning("Failed to process clip '%s': %s. Using fallback RGB ColorClip.", path, exc)
        return create_fallback_color_clip(target_duration, fallback_rgb)
