"""
RouteFlux API
FastAPI backend for GPX video generation
"""

import os
import uuid
import shutil
from pathlib import Path
from datetime import datetime
from typing import Optional

from fastapi import FastAPI, File, UploadFile, HTTPException, BackgroundTasks, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from backend.config import (
    HOST, PORT, DEBUG, 
    OUTPUT_DIR, TEMP_DIR,
    VideoPresets
)
from backend.gpx_parser import parse_gpx, parse_gpx_from_string, simplify_route
from backend.stats_calculator import calculate_stats
from backend.video_generator import VideoGenerator
from backend.map_renderer import create_thumbnail


# Initialize FastAPI app
app = FastAPI(
    title="RouteFlux API",
    description="GPX to 3D Video Generator for Instagram Reels & TikTok",
    version="0.1.0",
    docs_url="/docs",
    redoc_url="/redoc"
)

# CORS middleware for Flutter/web frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Serve output videos statically
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/videos", StaticFiles(directory=str(OUTPUT_DIR)), name="videos")

# Serve frontend static files
FRONTEND_DIR = Path(__file__).parent.parent / "frontend"
if FRONTEND_DIR.exists():
    app.mount("/app", StaticFiles(directory=str(FRONTEND_DIR), html=True), name="frontend")


# Pydantic models
class VideoGenerationRequest(BaseModel):
    duration_seconds: int = 30
    preset: str = "instagram_reels"  # instagram_reels, tiktok, youtube_shorts, landscape
    watermark: Optional[str] = "RouteFlux"


class VideoGenerationResponse(BaseModel):
    job_id: str
    status: str
    video_url: Optional[str] = None
    thumbnail_url: Optional[str] = None
    route_name: str
    stats: dict
    created_at: str


class RouteStatsResponse(BaseModel):
    route_name: str
    point_count: int
    bounds: dict
    stats: dict


# In-memory job storage (use Redis in production)
jobs: dict[str, dict] = {}


@app.get("/")
async def root():
    """Redirect to frontend app"""
    from fastapi.responses import RedirectResponse
    return RedirectResponse(url="/app/index.html")


@app.get("/api/health")
async def health():
    """API health check"""
    return {
        "name": "RouteFlux API",
        "version": "0.1.0",
        "status": "healthy",
        "docs": "/docs"
    }


@app.post("/api/v1/analyze-gpx", response_model=RouteStatsResponse)
async def analyze_gpx(file: UploadFile = File(...)):
    """
    Analyze GPX file and return route statistics without generating video.
    Useful for preview before video generation.
    """
    if not file.filename.lower().endswith('.gpx'):
        raise HTTPException(status_code=400, detail="File must be a .gpx file")
    
    try:
        # Read and parse GPX
        content = await file.read()
        gpx_string = content.decode('utf-8')
        route_data = parse_gpx_from_string(gpx_string)
        
        # Calculate stats
        stats = calculate_stats(route_data)
        
        return RouteStatsResponse(
            route_name=route_data.name,
            point_count=len(route_data.points),
            bounds=route_data.bounds,
            stats=stats.to_dict()
        )
        
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error processing GPX: {str(e)}")


@app.post("/api/v1/generate-video", response_model=VideoGenerationResponse)
async def generate_video(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    duration_seconds: int = Query(default=30, ge=5, le=60),
    preset: str = Query(default="instagram_reels"),
    watermark: Optional[str] = Query(default="RouteFlux")
):
    """
    Generate video from GPX file.
    Returns immediately with job_id, video is generated in background.
    """
    if not file.filename.lower().endswith('.gpx'):
        raise HTTPException(status_code=400, detail="File must be a .gpx file")
    
    # Validate preset
    valid_presets = ["instagram_reels", "tiktok", "youtube_shorts", "landscape"]
    if preset not in valid_presets:
        raise HTTPException(
            status_code=400, 
            detail=f"Invalid preset. Choose from: {valid_presets}"
        )
    
    try:
        # Create job
        job_id = str(uuid.uuid4())[:12]
        
        # Read and parse GPX
        content = await file.read()
        gpx_string = content.decode('utf-8')
        route_data = parse_gpx_from_string(gpx_string)
        
        # Simplify route if too many points
        if len(route_data.points) > 500:
            route_data = simplify_route(route_data, max_points=500)
        
        # Calculate stats
        stats = calculate_stats(route_data)
        
        # Create job entry
        jobs[job_id] = {
            "status": "processing",
            "route_name": route_data.name,
            "stats": stats.to_dict(),
            "video_url": None,
            "thumbnail_url": None,
            "created_at": datetime.now().isoformat(),
            "error": None
        }
        
        # Generate thumbnail synchronously (fast)
        thumbnail = create_thumbnail(route_data)
        thumbnail_path = OUTPUT_DIR / f"thumb_{job_id}.png"
        thumbnail.save(thumbnail_path)
        jobs[job_id]["thumbnail_url"] = f"/videos/thumb_{job_id}.png"
        
        # Start background video generation
        background_tasks.add_task(
            _generate_video_task,
            job_id,
            route_data,
            stats,
            duration_seconds,
            preset,
            watermark
        )
        
        return VideoGenerationResponse(
            job_id=job_id,
            status="processing",
            video_url=None,
            thumbnail_url=jobs[job_id]["thumbnail_url"],
            route_name=route_data.name,
            stats=stats.to_dict(),
            created_at=jobs[job_id]["created_at"]
        )
        
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error: {str(e)}")


async def _generate_video_task(
    job_id: str,
    route_data,
    stats,
    duration_seconds: int,
    preset: str,
    watermark: Optional[str]
):
    """Background task for video generation"""
    try:
        # Get preset
        presets = {
            "instagram_reels": VideoPresets.INSTAGRAM_REELS,
            "tiktok": VideoPresets.TIKTOK,
            "youtube_shorts": VideoPresets.YOUTUBE_SHORTS,
            "landscape": VideoPresets.STANDARD_LANDSCAPE
        }
        video_preset = presets.get(preset, VideoPresets.INSTAGRAM_REELS)
        
        # Generate video
        generator = VideoGenerator(preset=video_preset)
        output_path = OUTPUT_DIR / f"video_{job_id}.mp4"
        
        generator.generate_video(
            route_data=route_data,
            stats=stats,
            output_path=output_path,
            duration_seconds=duration_seconds,
            watermark=watermark
        )
        
        # Update job
        jobs[job_id]["status"] = "completed"
        jobs[job_id]["video_url"] = f"/videos/video_{job_id}.mp4"
        
    except Exception as e:
        jobs[job_id]["status"] = "failed"
        jobs[job_id]["error"] = str(e)


@app.get("/api/v1/job/{job_id}")
async def get_job_status(job_id: str):
    """Get status of video generation job"""
    if job_id not in jobs:
        raise HTTPException(status_code=404, detail="Job not found")
    
    job = jobs[job_id]
    return {
        "job_id": job_id,
        **job
    }


@app.get("/api/v1/download/{job_id}")
async def download_video(job_id: str):
    """Download generated video"""
    if job_id not in jobs:
        raise HTTPException(status_code=404, detail="Job not found")
    
    job = jobs[job_id]
    
    if job["status"] != "completed":
        raise HTTPException(
            status_code=400, 
            detail=f"Video not ready. Status: {job['status']}"
        )
    
    video_path = OUTPUT_DIR / f"video_{job_id}.mp4"
    
    if not video_path.exists():
        raise HTTPException(status_code=404, detail="Video file not found")
    
    return FileResponse(
        video_path,
        media_type="video/mp4",
        filename=f"routeflux_{job['route_name']}.mp4"
    )


@app.delete("/api/v1/job/{job_id}")
async def delete_job(job_id: str):
    """Delete job and associated files"""
    if job_id not in jobs:
        raise HTTPException(status_code=404, detail="Job not found")
    
    # Delete files
    video_path = OUTPUT_DIR / f"video_{job_id}.mp4"
    thumb_path = OUTPUT_DIR / f"thumb_{job_id}.png"
    
    if video_path.exists():
        video_path.unlink()
    if thumb_path.exists():
        thumb_path.unlink()
    
    # Remove job
    del jobs[job_id]
    
    return {"message": "Job deleted successfully"}


@app.get("/api/v1/presets")
async def get_presets():
    """Get available video presets"""
    return {
        "presets": {
            "instagram_reels": {
                "name": "Instagram Reels",
                "description": "Vertical 1080x1920, max 60s",
                **VideoPresets.INSTAGRAM_REELS
            },
            "tiktok": {
                "name": "TikTok",
                "description": "Vertical 1080x1920, max 60s",
                **VideoPresets.TIKTOK
            },
            "youtube_shorts": {
                "name": "YouTube Shorts",
                "description": "Vertical 1080x1920, max 60s",
                **VideoPresets.YOUTUBE_SHORTS
            },
            "landscape": {
                "name": "Standard Landscape",
                "description": "Horizontal 1920x1080, max 5min",
                **VideoPresets.STANDARD_LANDSCAPE
            }
        }
    }


# Run with: uvicorn backend.main:app --reload
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "backend.main:app",
        host=HOST,
        port=PORT,
        reload=DEBUG
    )
