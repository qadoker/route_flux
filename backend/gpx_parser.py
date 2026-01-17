"""
GPX Parser Module
Parses GPX files and extracts route data
"""

import gpxpy
import gpxpy.gpx
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional
from pathlib import Path


@dataclass
class RoutePoint:
    """Single point on a route"""
    latitude: float
    longitude: float
    elevation: Optional[float] = None
    timestamp: Optional[datetime] = None
    
    @property
    def coords(self) -> tuple[float, float]:
        return (self.latitude, self.longitude)
    
    @property
    def coords_lng_lat(self) -> tuple[float, float]:
        """Return (longitude, latitude) for mapping libraries"""
        return (self.longitude, self.latitude)


@dataclass
class RouteData:
    """Parsed route data from GPX file"""
    name: str
    points: list[RoutePoint] = field(default_factory=list)
    
    @property
    def coords(self) -> list[tuple[float, float]]:
        """List of (lat, lng) coordinates"""
        return [p.coords for p in self.points]
    
    @property
    def coords_lng_lat(self) -> list[tuple[float, float]]:
        """List of (lng, lat) coordinates for mapping libraries"""
        return [p.coords_lng_lat for p in self.points]
    
    @property
    def elevations(self) -> list[float]:
        """List of elevation values"""
        return [p.elevation or 0 for p in self.points]
    
    @property
    def timestamps(self) -> list[Optional[datetime]]:
        """List of timestamps"""
        return [p.timestamp for p in self.points]
    
    @property
    def has_elevation(self) -> bool:
        """Check if route has elevation data"""
        return any(p.elevation is not None for p in self.points)
    
    @property
    def has_timestamps(self) -> bool:
        """Check if route has timestamp data"""
        return any(p.timestamp is not None for p in self.points)
    
    @property
    def bounds(self) -> dict:
        """Get bounding box of route"""
        if not self.points:
            return {"min_lat": 0, "max_lat": 0, "min_lng": 0, "max_lng": 0}
        
        lats = [p.latitude for p in self.points]
        lngs = [p.longitude for p in self.points]
        
        return {
            "min_lat": min(lats),
            "max_lat": max(lats),
            "min_lng": min(lngs),
            "max_lng": max(lngs)
        }
    
    @property
    def center(self) -> tuple[float, float]:
        """Get center point of route"""
        bounds = self.bounds
        return (
            (bounds["min_lat"] + bounds["max_lat"]) / 2,
            (bounds["min_lng"] + bounds["max_lng"]) / 2
        )


def parse_gpx(file_path: str | Path) -> RouteData:
    """
    Parse GPX file and extract route data.
    
    Args:
        file_path: Path to GPX file
        
    Returns:
        RouteData object with parsed route information
        
    Raises:
        ValueError: If GPX file is invalid or contains no route data
    """
    file_path = Path(file_path)
    
    if not file_path.exists():
        raise FileNotFoundError(f"GPX file not found: {file_path}")
    
    with open(file_path, 'r', encoding='utf-8') as f:
        try:
            gpx = gpxpy.parse(f)
        except Exception as e:
            raise ValueError(f"Invalid GPX file: {e}")
    
    points: list[RoutePoint] = []
    route_name = gpx.name or file_path.stem
    
    # Extract points from tracks (most common)
    for track in gpx.tracks:
        if track.name and not route_name:
            route_name = track.name
            
        for segment in track.segments:
            for point in segment.points:
                points.append(RoutePoint(
                    latitude=point.latitude,
                    longitude=point.longitude,
                    elevation=point.elevation,
                    timestamp=point.time
                ))
    
    # If no tracks, try routes
    if not points:
        for route in gpx.routes:
            if route.name and not route_name:
                route_name = route.name
                
            for point in route.points:
                points.append(RoutePoint(
                    latitude=point.latitude,
                    longitude=point.longitude,
                    elevation=point.elevation,
                    timestamp=point.time
                ))
    
    # If no tracks or routes, try waypoints
    if not points:
        for waypoint in gpx.waypoints:
            points.append(RoutePoint(
                latitude=waypoint.latitude,
                longitude=waypoint.longitude,
                elevation=waypoint.elevation,
                timestamp=waypoint.time
            ))
    
    if not points:
        raise ValueError("GPX file contains no route data")
    
    return RouteData(name=route_name or "Untitled Route", points=points)


def parse_gpx_from_string(gpx_string: str) -> RouteData:
    """
    Parse GPX data from string.
    
    Args:
        gpx_string: GPX file content as string
        
    Returns:
        RouteData object with parsed route information
    """
    try:
        gpx = gpxpy.parse(gpx_string)
    except Exception as e:
        raise ValueError(f"Invalid GPX data: {e}")
    
    points: list[RoutePoint] = []
    route_name = gpx.name or "Untitled Route"
    
    for track in gpx.tracks:
        if track.name and route_name == "Untitled Route":
            route_name = track.name
            
        for segment in track.segments:
            for point in segment.points:
                points.append(RoutePoint(
                    latitude=point.latitude,
                    longitude=point.longitude,
                    elevation=point.elevation,
                    timestamp=point.time
                ))
    
    if not points:
        for route in gpx.routes:
            if route.name and route_name == "Untitled Route":
                route_name = route.name
                
            for point in route.points:
                points.append(RoutePoint(
                    latitude=point.latitude,
                    longitude=point.longitude,
                    elevation=point.elevation,
                    timestamp=point.time
                ))
    
    if not points:
        raise ValueError("GPX data contains no route data")
    
    return RouteData(name=route_name, points=points)


def simplify_route(route_data: RouteData, max_points: int = 500) -> RouteData:
    """
    Simplify route by reducing number of points.
    Uses Douglas-Peucker-like sampling for even distribution.
    
    Args:
        route_data: Original route data
        max_points: Maximum number of points to keep
        
    Returns:
        Simplified RouteData
    """
    if len(route_data.points) <= max_points:
        return route_data
    
    # Calculate step size for even sampling
    step = len(route_data.points) / max_points
    
    simplified_points = []
    for i in range(max_points):
        idx = int(i * step)
        simplified_points.append(route_data.points[idx])
    
    # Always include last point
    if simplified_points[-1] != route_data.points[-1]:
        simplified_points[-1] = route_data.points[-1]
    
    return RouteData(name=route_data.name, points=simplified_points)


def interpolate_elevation(route_data: RouteData) -> RouteData:
    """
    Interpolate missing elevation values.
    
    Args:
        route_data: Route data with possibly missing elevations
        
    Returns:
        RouteData with interpolated elevations
    """
    if not route_data.has_elevation:
        return route_data
    
    points = list(route_data.points)
    
    # Find indices with valid elevation
    valid_indices = [
        i for i, p in enumerate(points) 
        if p.elevation is not None
    ]
    
    if len(valid_indices) < 2:
        return route_data
    
    # Linear interpolation for missing values
    for i in range(len(points)):
        if points[i].elevation is None:
            # Find nearest valid points before and after
            before = max([j for j in valid_indices if j < i], default=None)
            after = min([j for j in valid_indices if j > i], default=None)
            
            if before is not None and after is not None:
                # Interpolate
                t = (i - before) / (after - before)
                elev = (
                    points[before].elevation * (1 - t) + 
                    points[after].elevation * t
                )
                points[i] = RoutePoint(
                    latitude=points[i].latitude,
                    longitude=points[i].longitude,
                    elevation=elev,
                    timestamp=points[i].timestamp
                )
            elif before is not None:
                points[i] = RoutePoint(
                    latitude=points[i].latitude,
                    longitude=points[i].longitude,
                    elevation=points[before].elevation,
                    timestamp=points[i].timestamp
                )
            elif after is not None:
                points[i] = RoutePoint(
                    latitude=points[i].latitude,
                    longitude=points[i].longitude,
                    elevation=points[after].elevation,
                    timestamp=points[i].timestamp
                )
    
    return RouteData(name=route_data.name, points=points)
