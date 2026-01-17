"""
Map Renderer Module
Renders 2D map frames with route animation for video generation.
MVP version using staticmap and Pillow.
"""

import io
import math
from pathlib import Path
from typing import Optional
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import staticmap
from backend.gpx_parser import RouteData
from backend.stats_calculator import RouteStats
from backend.config import VIDEO_WIDTH, VIDEO_HEIGHT, TEMP_DIR


class MapStyle:
    """Map tile styles - 100% FREE, no API key required"""
    
    # OpenStreetMap (completely free, most reliable)
    OSM = "https://tile.openstreetmap.org/{z}/{x}/{y}.png"
    
    # CartoDB/CARTO (free, no API key for raster tiles)
    # Use multiple subdomains for better performance: a, b, c, d
    CARTO_DARK = "https://a.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}.png"
    CARTO_LIGHT = "https://a.basemaps.cartocdn.com/light_all/{z}/{x}/{y}.png"
    CARTO_VOYAGER = "https://a.basemaps.cartocdn.com/rastertiles/voyager/{z}/{x}/{y}.png"
    
    # OpenTopoMap (free, good for elevation/outdoor routes)
    TOPO = "https://a.tile.opentopomap.org/{z}/{x}/{y}.png"
    
    # Wikimedia Maps (free)
    WIKIMEDIA = "https://maps.wikimedia.org/osm-intl/{z}/{x}/{y}.png"
    
    # Fallback list - all 100% free, no API key
    DARK_THEMES = [
        "https://a.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}.png",
        "https://b.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}.png",
        "https://c.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}.png",
        "https://tile.openstreetmap.org/{z}/{x}/{y}.png",  # OSM fallback
    ]
    
    LIGHT_THEMES = [
        "https://a.basemaps.cartocdn.com/light_all/{z}/{x}/{y}.png",
        "https://tile.openstreetmap.org/{z}/{x}/{y}.png",
    ]


class RouteRenderer:
    """Renders route frames for video generation"""
    
    def __init__(
        self,
        width: int = VIDEO_WIDTH,
        height: int = VIDEO_HEIGHT,
        tile_server: str = None,  # Will use CartoDB dark by default
        route_color: str = "#FF6B35",
        route_width: int = 4,
        traveled_color: str = "#00FF88",
        marker_color: str = "#FFFFFF"
    ):
        self.width = width
        self.height = height
        # Use CartoDB dark theme (100% free, no API key)
        self.tile_server = tile_server or MapStyle.CARTO_DARK
        self.fallback_servers = MapStyle.DARK_THEMES
        self.route_color = route_color
        self.route_width = route_width
        self.traveled_color = traveled_color
        self.marker_color = marker_color
        
    def _create_base_map(self, route_data: RouteData, tile_server: str = None) -> staticmap.StaticMap:
        """Create base map with route bounds"""
        server = tile_server or self.tile_server
        m = staticmap.StaticMap(
            self.width, 
            self.height, 
            url_template=server,
            tile_request_timeout=30
        )
        return m
    
    def _render_with_fallback(self, render_func, route_data: RouteData):
        """Try rendering with fallback servers if primary fails"""
        last_error = None
        
        for i, server in enumerate(self.fallback_servers):
            try:
                self.tile_server = server
                return render_func()
            except Exception as e:
                last_error = e
                print(f"  ⚠️ Tile server {i+1} failed, trying next...")
                continue
        
        # If all servers fail, return a placeholder image
        print(f"  ❌ All tile servers failed: {last_error}")
        return self._create_placeholder_image()
    
    def _create_placeholder_image(self) -> Image.Image:
        """Create a placeholder image when map tiles fail"""
        img = Image.new('RGB', (self.width, self.height), '#1a1a2e')
        draw = ImageDraw.Draw(img)
        
        # Draw a simple message
        try:
            font = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 36)
        except:
            font = ImageFont.load_default()
        
        text = "Map loading..."
        draw.text(
            (self.width // 2 - 100, self.height // 2),
            text,
            font=font,
            fill="#666666"
        )
        return img

    def _get_optimal_zoom(self, route_data: RouteData) -> int:
        """Calculate optimal zoom level for route"""
        bounds = route_data.bounds
        lat_diff = bounds["max_lat"] - bounds["min_lat"]
        lng_diff = bounds["max_lng"] - bounds["min_lng"]
        
        # Rough zoom calculation
        max_diff = max(lat_diff, lng_diff)
        
        if max_diff > 10:
            return 6
        elif max_diff > 5:
            return 7
        elif max_diff > 2:
            return 8
        elif max_diff > 1:
            return 9
        elif max_diff > 0.5:
            return 10
        elif max_diff > 0.2:
            return 11
        elif max_diff > 0.1:
            return 12
        elif max_diff > 0.05:
            return 13
        else:
            return 14
    
    def render_static_map(self, route_data: RouteData) -> Image.Image:
        """
        Render a static map showing the full route.
        
        Args:
            route_data: Parsed route data
            
        Returns:
            PIL Image of the map
        """
        coords = route_data.coords_lng_lat
        
        # Try each fallback server
        for server in self.fallback_servers:
            try:
                m = self._create_base_map(route_data, tile_server=server)
                
                # Add route line
                line = staticmap.Line(coords, self.route_color, self.route_width)
                m.add_line(line)
                
                # Add start/end markers
                if coords:
                    start_marker = staticmap.CircleMarker(
                        coords[0], "#00FF00", 12
                    )
                    end_marker = staticmap.CircleMarker(
                        coords[-1], "#FF0000", 12
                    )
                    m.add_marker(start_marker)
                    m.add_marker(end_marker)
                
                # Render
                image = m.render()
                return image
                
            except Exception as e:
                print(f"  ⚠️ Map server failed: {server[:50]}...")
                continue
        
        # Fallback to placeholder
        return self._create_placeholder_image()
    
    def render_animation_frame(
        self,
        route_data: RouteData,
        progress: float,
        stats: Optional[RouteStats] = None,
        show_stats: bool = True,
        show_elevation_profile: bool = True
    ) -> Image.Image:
        """
        Render a single animation frame.
        
        Args:
            route_data: Parsed route data
            progress: Animation progress (0.0 to 1.0)
            stats: Route statistics for overlay
            show_stats: Whether to show stats overlay
            show_elevation_profile: Whether to show elevation profile
            
        Returns:
            PIL Image of the frame
        """
        coords = route_data.coords_lng_lat
        
        if not coords:
            return Image.new('RGB', (self.width, self.height), '#1a1a2e')
        
        # Calculate how many points to show based on progress
        num_points = max(2, int(len(coords) * progress))
        traveled_coords = coords[:num_points]
        remaining_coords = coords[num_points - 1:] if num_points < len(coords) else []
        
        # Try rendering with fallback servers
        image = None
        for server in self.fallback_servers:
            try:
                m = self._create_base_map(route_data, tile_server=server)
                
                # Add remaining route (dimmed)
                if remaining_coords and len(remaining_coords) >= 2:
                    remaining_line = staticmap.Line(
                        remaining_coords, "#444444", self.route_width
                    )
                    m.add_line(remaining_line)
                
                # Add traveled route (highlighted)
                if len(traveled_coords) >= 2:
                    traveled_line = staticmap.Line(
                        traveled_coords, self.traveled_color, self.route_width + 2
                    )
                    m.add_line(traveled_line)
                
                # Add current position marker
                if traveled_coords:
                    current_pos = traveled_coords[-1]
                    current_marker = staticmap.CircleMarker(
                        current_pos, self.marker_color, 15
                    )
                    m.add_marker(current_marker)
                
                # Add start marker
                start_marker = staticmap.CircleMarker(
                    coords[0], "#00FF00", 10
                )
                m.add_marker(start_marker)
                
                # Render base map
                image = m.render()
                break  # Success, exit loop
                
            except Exception as e:
                continue  # Try next server
        
        # If all servers failed, use placeholder
        if image is None:
            image = self._create_placeholder_image()
        
        # Add overlays using PIL
        if show_stats and stats:
            image = self._add_stats_overlay(image, stats, progress)
        
        if show_elevation_profile and route_data.has_elevation:
            image = self._add_elevation_profile(image, route_data, progress)
        
        return image
    
    def _add_stats_overlay(
        self, 
        image: Image.Image, 
        stats: RouteStats,
        progress: float
    ) -> Image.Image:
        """Add statistics overlay to image"""
        draw = ImageDraw.Draw(image)
        
        # Try to load a nice font, fallback to default
        try:
            font_large = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 48)
            font_medium = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 36)
            font_small = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 28)
        except:
            font_large = ImageFont.load_default()
            font_medium = font_large
            font_small = font_large
        
        # Semi-transparent background for stats
        overlay = Image.new('RGBA', image.size, (0, 0, 0, 0))
        overlay_draw = ImageDraw.Draw(overlay)
        
        # Top stats bar
        overlay_draw.rectangle(
            [(0, 0), (self.width, 180)],
            fill=(0, 0, 0, 180)
        )
        
        # Current progress stats
        current_distance = stats.total_distance_km * progress
        current_time = stats.duration_seconds * progress
        current_elevation = stats.elevation_gain_m * progress
        
        # Draw stats
        y_offset = 30
        
        # Distance
        draw.text(
            (40, y_offset),
            f"{current_distance:.1f} km",
            font=font_large,
            fill="#00FF88"
        )
        draw.text(
            (40, y_offset + 50),
            f"of {stats.total_distance_km:.1f} km",
            font=font_small,
            fill="#888888"
        )
        
        # Speed
        draw.text(
            (self.width // 2 - 80, y_offset),
            f"{stats.avg_speed_kmh:.1f}",
            font=font_large,
            fill="#FFFFFF"
        )
        draw.text(
            (self.width // 2 - 80, y_offset + 50),
            "km/h avg",
            font=font_small,
            fill="#888888"
        )
        
        # Duration
        from backend.stats_calculator import format_duration
        draw.text(
            (self.width - 200, y_offset),
            format_duration(current_time),
            font=font_large,
            fill="#FF6B35"
        )
        draw.text(
            (self.width - 200, y_offset + 50),
            f"of {stats.duration_formatted}",
            font=font_small,
            fill="#888888"
        )
        
        # Progress bar
        bar_y = 140
        bar_height = 8
        draw.rectangle(
            [(40, bar_y), (self.width - 40, bar_y + bar_height)],
            fill="#333333"
        )
        draw.rectangle(
            [(40, bar_y), (40 + (self.width - 80) * progress, bar_y + bar_height)],
            fill="#00FF88"
        )
        
        # Composite overlay
        image = image.convert('RGBA')
        image = Image.alpha_composite(image, overlay)
        
        return image.convert('RGB')
    
    def _add_elevation_profile(
        self,
        image: Image.Image,
        route_data: RouteData,
        progress: float
    ) -> Image.Image:
        """Add elevation profile graph to bottom of image"""
        draw = ImageDraw.Draw(image)
        
        elevations = route_data.elevations
        if not elevations or len(elevations) < 2:
            return image
        
        # Profile dimensions
        profile_height = 200
        profile_y = self.height - profile_height - 40
        margin = 40
        profile_width = self.width - (margin * 2)
        
        # Semi-transparent background
        overlay = Image.new('RGBA', image.size, (0, 0, 0, 0))
        overlay_draw = ImageDraw.Draw(overlay)
        overlay_draw.rectangle(
            [(0, profile_y - 20), (self.width, self.height)],
            fill=(0, 0, 0, 160)
        )
        
        # Normalize elevations
        min_elev = min(elevations)
        max_elev = max(elevations)
        elev_range = max_elev - min_elev if max_elev != min_elev else 1
        
        # Draw elevation profile
        points = []
        for i, elev in enumerate(elevations):
            x = margin + (i / len(elevations)) * profile_width
            y = profile_y + profile_height - ((elev - min_elev) / elev_range) * (profile_height - 40)
            points.append((x, y))
        
        # Fill under the curve
        fill_points = [(margin, profile_y + profile_height)] + points + [(margin + profile_width, profile_y + profile_height)]
        overlay_draw.polygon(fill_points, fill=(100, 100, 100, 100))
        
        # Draw the line
        if len(points) >= 2:
            overlay_draw.line(points, fill=(150, 150, 150, 200), width=2)
        
        # Highlight traveled portion
        progress_idx = int(len(points) * progress)
        if progress_idx >= 2:
            traveled_points = points[:progress_idx]
            traveled_fill = [(margin, profile_y + profile_height)] + traveled_points + [(traveled_points[-1][0], profile_y + profile_height)]
            overlay_draw.polygon(traveled_fill, fill=(0, 255, 136, 80))
            overlay_draw.line(traveled_points, fill=(0, 255, 136, 255), width=3)
        
        # Current position marker
        if progress_idx < len(points):
            cx, cy = points[min(progress_idx, len(points) - 1)]
            overlay_draw.ellipse(
                [(cx - 8, cy - 8), (cx + 8, cy + 8)],
                fill=(255, 255, 255, 255)
            )
        
        # Elevation labels
        try:
            font = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 24)
        except:
            font = ImageFont.load_default()
        
        overlay_draw.text(
            (margin, profile_y - 15),
            f"↑ {max_elev:.0f}m",
            font=font,
            fill=(200, 200, 200, 255)
        )
        overlay_draw.text(
            (margin, profile_y + profile_height - 25),
            f"↓ {min_elev:.0f}m",
            font=font,
            fill=(200, 200, 200, 255)
        )
        
        # Composite
        image = image.convert('RGBA')
        image = Image.alpha_composite(image, overlay)
        
        return image.convert('RGB')
    
    def render_all_frames(
        self,
        route_data: RouteData,
        stats: RouteStats,
        fps: int = 30,
        duration_seconds: int = 30,
        output_dir: Optional[Path] = None
    ) -> list[Path]:
        """
        Render all frames for the animation.
        
        Args:
            route_data: Parsed route data
            stats: Route statistics
            fps: Frames per second
            duration_seconds: Total video duration
            output_dir: Directory to save frames
            
        Returns:
            List of paths to rendered frames
        """
        output_dir = output_dir or TEMP_DIR
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        
        total_frames = fps * duration_seconds
        frame_paths = []
        
        print(f"Rendering {total_frames} frames...")
        
        for i in range(total_frames):
            progress = i / (total_frames - 1) if total_frames > 1 else 1.0
            
            # Add easing for smoother animation
            eased_progress = self._ease_in_out(progress)
            
            frame = self.render_animation_frame(
                route_data,
                eased_progress,
                stats,
                show_stats=True,
                show_elevation_profile=True
            )
            
            frame_path = output_dir / f"frame_{i:05d}.png"
            frame.save(frame_path, "PNG")
            frame_paths.append(frame_path)
            
            if (i + 1) % 30 == 0:
                print(f"  Rendered {i + 1}/{total_frames} frames ({(i + 1) / total_frames * 100:.1f}%)")
        
        print(f"Finished rendering {total_frames} frames")
        return frame_paths
    
    def _ease_in_out(self, t: float) -> float:
        """Ease in-out function for smooth animation"""
        if t < 0.5:
            return 2 * t * t
        else:
            return 1 - pow(-2 * t + 2, 2) / 2


def create_thumbnail(route_data: RouteData, size: tuple[int, int] = (400, 400)) -> Image.Image:
    """
    Create a thumbnail image of the route.
    
    Args:
        route_data: Parsed route data
        size: Thumbnail size (width, height)
        
    Returns:
        PIL Image thumbnail
    """
    renderer = RouteRenderer(
        width=size[0],
        height=size[1],
        tile_server=MapStyle.CARTO_DARK
    )
    return renderer.render_static_map(route_data)
