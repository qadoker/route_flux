"""
Stats Calculator Module
Calculates route statistics: distance, duration, speed, elevation
"""

from dataclasses import dataclass
from datetime import timedelta
from geopy.distance import geodesic
from backend.gpx_parser import RouteData


@dataclass
class RouteStats:
    """Route statistics"""
    total_distance_km: float
    total_distance_mi: float
    duration_seconds: float
    duration_formatted: str
    avg_speed_kmh: float
    avg_speed_mph: float
    max_speed_kmh: float
    elevation_gain_m: float
    elevation_loss_m: float
    max_elevation_m: float
    min_elevation_m: float
    start_elevation_m: float
    end_elevation_m: float
    point_count: int
    
    def to_dict(self) -> dict:
        """Convert to dictionary for JSON serialization"""
        return {
            "distance": {
                "km": round(self.total_distance_km, 2),
                "mi": round(self.total_distance_mi, 2)
            },
            "duration": {
                "seconds": round(self.duration_seconds),
                "formatted": self.duration_formatted
            },
            "speed": {
                "avg_kmh": round(self.avg_speed_kmh, 1),
                "avg_mph": round(self.avg_speed_mph, 1),
                "max_kmh": round(self.max_speed_kmh, 1)
            },
            "elevation": {
                "gain_m": round(self.elevation_gain_m),
                "loss_m": round(self.elevation_loss_m),
                "max_m": round(self.max_elevation_m),
                "min_m": round(self.min_elevation_m),
                "start_m": round(self.start_elevation_m),
                "end_m": round(self.end_elevation_m)
            },
            "point_count": self.point_count
        }
    
    def get_overlay_text(self, style: str = "compact") -> str:
        """
        Generate text for video overlay.
        
        Args:
            style: 'compact', 'detailed', or 'minimal'
        """
        if style == "minimal":
            return f"{self.total_distance_km:.1f} km"
        
        elif style == "compact":
            lines = [
                f"📍 {self.total_distance_km:.1f} km",
                f"⏱️ {self.duration_formatted}",
                f"⚡ {self.avg_speed_kmh:.1f} km/h",
            ]
            if self.elevation_gain_m > 0:
                lines.append(f"⛰️ +{self.elevation_gain_m:.0f} m")
            return "\n".join(lines)
        
        else:  # detailed
            lines = [
                f"Distance: {self.total_distance_km:.2f} km ({self.total_distance_mi:.2f} mi)",
                f"Duration: {self.duration_formatted}",
                f"Avg Speed: {self.avg_speed_kmh:.1f} km/h ({self.avg_speed_mph:.1f} mph)",
                f"Elevation Gain: +{self.elevation_gain_m:.0f} m",
                f"Elevation Loss: -{self.elevation_loss_m:.0f} m",
                f"Max Elevation: {self.max_elevation_m:.0f} m",
            ]
            return "\n".join(lines)


def calculate_stats(route_data: RouteData) -> RouteStats:
    """
    Calculate comprehensive statistics for a route.
    
    Args:
        route_data: Parsed route data
        
    Returns:
        RouteStats object with all calculated statistics
    """
    points = route_data.points
    
    if not points:
        return RouteStats(
            total_distance_km=0, total_distance_mi=0,
            duration_seconds=0, duration_formatted="0:00",
            avg_speed_kmh=0, avg_speed_mph=0, max_speed_kmh=0,
            elevation_gain_m=0, elevation_loss_m=0,
            max_elevation_m=0, min_elevation_m=0,
            start_elevation_m=0, end_elevation_m=0,
            point_count=0
        )
    
    # Calculate total distance
    total_distance_km = 0.0
    segment_distances = []
    
    for i in range(len(points) - 1):
        dist = geodesic(points[i].coords, points[i + 1].coords).kilometers
        total_distance_km += dist
        segment_distances.append(dist)
    
    total_distance_mi = total_distance_km * 0.621371
    
    # Calculate duration
    duration_seconds = 0.0
    segment_times = []
    
    if route_data.has_timestamps:
        valid_timestamps = [
            (i, p.timestamp) for i, p in enumerate(points) 
            if p.timestamp is not None
        ]
        
        if len(valid_timestamps) >= 2:
            first_ts = valid_timestamps[0][1]
            last_ts = valid_timestamps[-1][1]
            duration_seconds = (last_ts - first_ts).total_seconds()
            
            # Calculate segment times for speed analysis
            for i in range(len(valid_timestamps) - 1):
                idx1, ts1 = valid_timestamps[i]
                idx2, ts2 = valid_timestamps[i + 1]
                segment_times.append((idx1, idx2, (ts2 - ts1).total_seconds()))
    
    # Format duration
    duration_formatted = format_duration(duration_seconds)
    
    # Calculate speeds
    avg_speed_kmh = 0.0
    max_speed_kmh = 0.0
    
    if duration_seconds > 0:
        avg_speed_kmh = total_distance_km / (duration_seconds / 3600)
        
        # Calculate max speed from segments
        for i, (idx1, idx2, seg_time) in enumerate(segment_times):
            if seg_time > 0:
                # Sum distances for this time segment
                seg_dist = sum(segment_distances[idx1:idx2])
                seg_speed = seg_dist / (seg_time / 3600)
                max_speed_kmh = max(max_speed_kmh, seg_speed)
    
    avg_speed_mph = avg_speed_kmh * 0.621371
    
    # Calculate elevation stats
    elevations = [p.elevation for p in points if p.elevation is not None]
    
    elevation_gain_m = 0.0
    elevation_loss_m = 0.0
    max_elevation_m = 0.0
    min_elevation_m = 0.0
    start_elevation_m = 0.0
    end_elevation_m = 0.0
    
    if elevations:
        max_elevation_m = max(elevations)
        min_elevation_m = min(elevations)
        start_elevation_m = elevations[0]
        end_elevation_m = elevations[-1]
        
        # Calculate gain/loss with smoothing to reduce GPS noise
        smoothed = smooth_elevation(elevations, window_size=5)
        
        for i in range(len(smoothed) - 1):
            diff = smoothed[i + 1] - smoothed[i]
            if diff > 0:
                elevation_gain_m += diff
            else:
                elevation_loss_m += abs(diff)
    
    return RouteStats(
        total_distance_km=total_distance_km,
        total_distance_mi=total_distance_mi,
        duration_seconds=duration_seconds,
        duration_formatted=duration_formatted,
        avg_speed_kmh=avg_speed_kmh,
        avg_speed_mph=avg_speed_mph,
        max_speed_kmh=max_speed_kmh,
        elevation_gain_m=elevation_gain_m,
        elevation_loss_m=elevation_loss_m,
        max_elevation_m=max_elevation_m,
        min_elevation_m=min_elevation_m,
        start_elevation_m=start_elevation_m,
        end_elevation_m=end_elevation_m,
        point_count=len(points)
    )


def format_duration(seconds: float) -> str:
    """
    Format duration in seconds to human-readable string.
    
    Args:
        seconds: Duration in seconds
        
    Returns:
        Formatted string like "1h 23m" or "45m 30s"
    """
    if seconds <= 0:
        return "0:00"
    
    td = timedelta(seconds=int(seconds))
    hours = td.seconds // 3600
    minutes = (td.seconds % 3600) // 60
    secs = td.seconds % 60
    
    if td.days > 0:
        return f"{td.days}d {hours}h {minutes}m"
    elif hours > 0:
        return f"{hours}h {minutes}m"
    elif minutes > 0:
        return f"{minutes}m {secs}s"
    else:
        return f"{secs}s"


def smooth_elevation(elevations: list[float], window_size: int = 5) -> list[float]:
    """
    Smooth elevation data using moving average to reduce GPS noise.
    
    Args:
        elevations: List of elevation values
        window_size: Size of smoothing window
        
    Returns:
        Smoothed elevation values
    """
    if len(elevations) < window_size:
        return elevations
    
    smoothed = []
    half_window = window_size // 2
    
    for i in range(len(elevations)):
        start = max(0, i - half_window)
        end = min(len(elevations), i + half_window + 1)
        window = elevations[start:end]
        smoothed.append(sum(window) / len(window))
    
    return smoothed


def calculate_segment_stats(route_data: RouteData, num_segments: int = 10) -> list[dict]:
    """
    Calculate statistics for route segments.
    Useful for showing progress during video animation.
    
    Args:
        route_data: Parsed route data
        num_segments: Number of segments to divide route into
        
    Returns:
        List of segment statistics
    """
    points = route_data.points
    if len(points) < 2:
        return []
    
    segment_size = max(1, len(points) // num_segments)
    segments = []
    
    cumulative_distance = 0.0
    cumulative_elevation_gain = 0.0
    
    for i in range(0, len(points), segment_size):
        segment_points = points[i:i + segment_size]
        
        if len(segment_points) < 2:
            continue
        
        # Distance for this segment
        segment_distance = sum(
            geodesic(segment_points[j].coords, segment_points[j + 1].coords).kilometers
            for j in range(len(segment_points) - 1)
        )
        cumulative_distance += segment_distance
        
        # Elevation for this segment
        segment_elevations = [
            p.elevation for p in segment_points 
            if p.elevation is not None
        ]
        
        segment_gain = 0.0
        if len(segment_elevations) >= 2:
            for j in range(len(segment_elevations) - 1):
                diff = segment_elevations[j + 1] - segment_elevations[j]
                if diff > 0:
                    segment_gain += diff
        
        cumulative_elevation_gain += segment_gain
        
        segments.append({
            "start_index": i,
            "end_index": min(i + segment_size, len(points) - 1),
            "segment_distance_km": round(segment_distance, 2),
            "cumulative_distance_km": round(cumulative_distance, 2),
            "segment_elevation_gain_m": round(segment_gain),
            "cumulative_elevation_gain_m": round(cumulative_elevation_gain),
            "progress_percent": round(
                (min(i + segment_size, len(points)) / len(points)) * 100
            )
        })
    
    return segments
