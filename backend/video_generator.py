"""
Video Generator Module
Combines rendered frames into final video with MoviePy.
"""

import os
import shutil
from pathlib import Path
from typing import Optional
from moviepy.editor import (
    ImageSequenceClip,
    TextClip,
    CompositeVideoClip,
    AudioFileClip,
    ColorClip
)
from PIL import Image
from backend.config import (
    VIDEO_FPS, VIDEO_WIDTH, VIDEO_HEIGHT, 
    OUTPUT_DIR, TEMP_DIR, MAX_VIDEO_DURATION,
    VideoPresets
)
from backend.gpx_parser import RouteData
from backend.stats_calculator import RouteStats
from backend.map_renderer import RouteRenderer


class VideoGenerator:
    """Generates videos from route data"""
    
    def __init__(
        self,
        preset: dict = None,
        fps: int = VIDEO_FPS,
        width: int = VIDEO_WIDTH,
        height: int = VIDEO_HEIGHT
    ):
        if preset:
            self.fps = preset.get("fps", fps)
            self.width = preset.get("width", width)
            self.height = preset.get("height", height)
            self.max_duration = preset.get("max_duration", MAX_VIDEO_DURATION)
            self.codec = preset.get("codec", "libx264")
            self.audio_codec = preset.get("audio_codec", "aac")
        else:
            self.fps = fps
            self.width = width
            self.height = height
            self.max_duration = MAX_VIDEO_DURATION
            self.codec = "libx264"
            self.audio_codec = "aac"
    
    def generate_video(
        self,
        route_data: RouteData,
        stats: RouteStats,
        output_path: Optional[str | Path] = None,
        duration_seconds: int = 30,
        music_path: Optional[str | Path] = None,
        watermark: Optional[str] = "RouteFlux",
        cleanup_frames: bool = True
    ) -> Path:
        """
        Generate complete video from route data.
        
        Args:
            route_data: Parsed route data
            stats: Calculated route statistics
            output_path: Path for output video file
            duration_seconds: Video duration in seconds
            music_path: Optional background music file
            watermark: Optional watermark text
            cleanup_frames: Whether to delete temp frames after
            
        Returns:
            Path to generated video file
        """
        # Ensure output directory exists
        OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        
        # Generate output path if not provided
        if output_path is None:
            import uuid
            video_id = str(uuid.uuid4())[:8]
            output_path = OUTPUT_DIR / f"routeflux_{video_id}.mp4"
        else:
            output_path = Path(output_path)
        
        # Limit duration
        duration_seconds = min(duration_seconds, self.max_duration)
        
        # Create temporary directory for frames
        frame_dir = TEMP_DIR / f"frames_{output_path.stem}"
        frame_dir.mkdir(parents=True, exist_ok=True)
        
        try:
            # Step 1: Render frames
            print(f"📍 Rendering {duration_seconds}s video at {self.fps} FPS...")
            renderer = RouteRenderer(
                width=self.width,
                height=self.height
            )
            
            frame_paths = renderer.render_all_frames(
                route_data=route_data,
                stats=stats,
                fps=self.fps,
                duration_seconds=duration_seconds,
                output_dir=frame_dir
            )
            
            # Step 2: Create video clip from frames
            print("🎬 Creating video clip...")
            frame_files = sorted([str(p) for p in frame_paths])
            clip = ImageSequenceClip(frame_files, fps=self.fps)
            
            # Step 3: Add watermark if specified
            if watermark:
                clip = self._add_watermark(clip, watermark)
            
            # Step 4: Add music if specified
            if music_path and Path(music_path).exists():
                clip = self._add_music(clip, music_path)
            
            # Step 5: Export video
            print(f"💾 Exporting video to {output_path}...")
            clip.write_videofile(
                str(output_path),
                fps=self.fps,
                codec=self.codec,
                audio_codec=self.audio_codec if music_path else None,
                preset="medium",
                threads=4,
                logger=None  # Suppress moviepy output
            )
            
            # Cleanup
            clip.close()
            
            print(f"✅ Video generated successfully: {output_path}")
            return output_path
            
        finally:
            # Cleanup temporary frames
            if cleanup_frames and frame_dir.exists():
                shutil.rmtree(frame_dir)
    
    def _add_watermark(
        self, 
        clip: ImageSequenceClip, 
        watermark: str
    ) -> CompositeVideoClip:
        """Add watermark text to video"""
        try:
            watermark_clip = TextClip(
                watermark,
                fontsize=24,
                color='white',
                font='Helvetica-Bold'
            ).set_opacity(0.6)
        except:
            # Fallback if font not available
            watermark_clip = TextClip(
                watermark,
                fontsize=24,
                color='white'
            ).set_opacity(0.6)
        
        watermark_clip = watermark_clip.set_position(
            (self.width - 180, self.height - 60)
        ).set_duration(clip.duration)
        
        return CompositeVideoClip([clip, watermark_clip])
    
    def _add_music(
        self, 
        clip: ImageSequenceClip, 
        music_path: str | Path
    ) -> ImageSequenceClip:
        """Add background music to video"""
        audio = AudioFileClip(str(music_path))
        
        # Loop or trim audio to match video duration
        if audio.duration < clip.duration:
            # Loop audio
            from moviepy.editor import concatenate_audioclips
            loops_needed = int(clip.duration / audio.duration) + 1
            audio = concatenate_audioclips([audio] * loops_needed)
        
        audio = audio.subclip(0, clip.duration)
        
        # Fade in/out
        audio = audio.audio_fadein(1).audio_fadeout(2)
        
        return clip.set_audio(audio)
    
    def generate_preview(
        self,
        route_data: RouteData,
        stats: RouteStats,
        output_path: Optional[str | Path] = None,
        duration_seconds: int = 5
    ) -> Path:
        """
        Generate a short preview video (for quick processing).
        
        Args:
            route_data: Parsed route data
            stats: Route statistics
            output_path: Output path
            duration_seconds: Preview duration
            
        Returns:
            Path to preview video
        """
        if output_path is None:
            import uuid
            video_id = str(uuid.uuid4())[:8]
            output_path = OUTPUT_DIR / f"preview_{video_id}.mp4"
        
        return self.generate_video(
            route_data=route_data,
            stats=stats,
            output_path=output_path,
            duration_seconds=duration_seconds,
            watermark="RouteFlux Preview",
            cleanup_frames=True
        )


def generate_video_from_gpx(
    gpx_path: str | Path,
    output_path: Optional[str | Path] = None,
    duration_seconds: int = 30,
    preset: str = "instagram_reels"
) -> dict:
    """
    High-level function to generate video from GPX file.
    
    Args:
        gpx_path: Path to GPX file
        output_path: Optional output path
        duration_seconds: Video duration
        preset: Video preset name
        
    Returns:
        Dictionary with video info and path
    """
    from backend.gpx_parser import parse_gpx
    from backend.stats_calculator import calculate_stats
    
    # Select preset
    presets = {
        "instagram_reels": VideoPresets.INSTAGRAM_REELS,
        "tiktok": VideoPresets.TIKTOK,
        "youtube_shorts": VideoPresets.YOUTUBE_SHORTS,
        "landscape": VideoPresets.STANDARD_LANDSCAPE
    }
    video_preset = presets.get(preset, VideoPresets.INSTAGRAM_REELS)
    
    # Parse GPX
    print(f"📂 Parsing GPX file: {gpx_path}")
    route_data = parse_gpx(gpx_path)
    print(f"   Found {len(route_data.points)} points")
    
    # Calculate stats
    print("📊 Calculating statistics...")
    stats = calculate_stats(route_data)
    print(f"   Distance: {stats.total_distance_km:.2f} km")
    print(f"   Duration: {stats.duration_formatted}")
    print(f"   Elevation gain: {stats.elevation_gain_m:.0f} m")
    
    # Generate video
    generator = VideoGenerator(preset=video_preset)
    video_path = generator.generate_video(
        route_data=route_data,
        stats=stats,
        output_path=output_path,
        duration_seconds=duration_seconds
    )
    
    return {
        "video_path": str(video_path),
        "route_name": route_data.name,
        "stats": stats.to_dict(),
        "duration_seconds": duration_seconds,
        "preset": preset
    }


# Convenience function for CLI usage
if __name__ == "__main__":
    import sys
    
    if len(sys.argv) < 2:
        print("Usage: python video_generator.py <gpx_file> [duration_seconds]")
        sys.exit(1)
    
    gpx_file = sys.argv[1]
    duration = int(sys.argv[2]) if len(sys.argv) > 2 else 30
    
    result = generate_video_from_gpx(gpx_file, duration_seconds=duration)
    print(f"\n🎉 Video generated: {result['video_path']}")
