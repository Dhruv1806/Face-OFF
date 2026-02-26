from fastapi import FastAPI, File, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
import shutil
import os
import uuid
import asyncio
from pathlib import Path
from pydantic import BaseModel
from typing import List, Dict

class ConnectionManager:
    def __init__(self):
        self.active_connections: Dict[str, List[WebSocket]] = {}

    async def connect(self, websocket: WebSocket, job_id: str):
        await websocket.accept()
        if job_id not in self.active_connections:
            self.active_connections[job_id] = []
        self.active_connections[job_id].append(websocket)

    def disconnect(self, websocket: WebSocket, job_id: str):
        if job_id in self.active_connections:
            self.active_connections[job_id].remove(websocket)
            if not self.active_connections[job_id]:
                del self.active_connections[job_id]

    async def send_progress(self, job_id: str, progress: int, message: str):
        if job_id in self.active_connections:
            for connection in self.active_connections[job_id]:
                try:
                    await connection.send_json({
                        "progress": progress,
                        "message": message
                    })
                except Exception:
                    pass

manager = ConnectionManager()

class ProcessRequest(BaseModel):
    effect: str
    subjects: List[List[List[float]]]

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Create directories
UPLOAD_DIR = Path("uploads")
OUTPUT_DIR = Path("outputs")
UPLOAD_DIR.mkdir(exist_ok=True)
OUTPUT_DIR.mkdir(exist_ok=True)

@app.get("/")
async def root():
    return {"message": "FaceOff Backend is running! 🎭"}

@app.get("/health")
async def health():
    return {"status": "healthy"}

@app.post("/upload")
async def upload_video(file: UploadFile = File(...)):
    """Upload video and return job ID"""
    # Generate unique job ID
    job_id = str(uuid.uuid4())
    
    # Save uploaded file
    video_path = UPLOAD_DIR / f"{job_id}_{file.filename}"
    with video_path.open("wb") as buffer:
        shutil.copyfileobj(file.file, buffer)
    
    return {
        "job_id": job_id,
        "filename": file.filename,
        "message": "Video uploaded successfully",
        "video_path": str(video_path)
    }

@app.get("/frame/{job_id}")
async def get_first_frame(job_id: str):
    """Extract and return first frame of video"""
    import cv2
    
    # Find the video file
    video_files = list(UPLOAD_DIR.glob(f"{job_id}_*"))
    if not video_files:
        return {"error": "Video not found"}
    
    video_path = video_files[0]
    frame_path = UPLOAD_DIR / f"{job_id}_frame.jpg"
    
    # Extract first frame if not already extracted
    if not frame_path.exists():
        cap = cv2.VideoCapture(str(video_path))
        ret, frame = cap.read()
        cap.release()
        
        if ret:
            cv2.imwrite(str(frame_path), frame)
        else:
            return {"error": "Could not extract frame"}
    return FileResponse(path=frame_path, media_type="image/jpeg")


@app.post("/process/{job_id}")
async def process_video(job_id: str, request: ProcessRequest):
    """Start video processing"""
    from processor import VideoProcessor
    
    # Find uploaded video
    video_files = list(UPLOAD_DIR.glob(f"{job_id}_*"))
    if not video_files:
        return {"error": "Video not found"}
    
    # Filter for video files only
    video_path = None
    for f in video_files:
        if f.suffix.lower() in ['.mp4', '.avi', '.mov', '.mkv']:
            video_path = f
            break
    
    if not video_path:
        return {"error": "No video file found"}
    
    output_path = OUTPUT_DIR / f"{job_id}_output.mp4"
    
    # Capture the current (main) event loop before starting the background thread
    main_loop = asyncio.get_running_loop()
    
    def progress_callback(progress, message):
        print(f"Progress: {progress}% - {message}")
        if not main_loop.is_closed():
            asyncio.run_coroutine_threadsafe(
                manager.send_progress(job_id, progress, message),
                main_loop
            )
            
    try:
        processor = VideoProcessor()
        # Run the blocking video processing in a separate thread so it doesn't block FastAPI
        await asyncio.to_thread(
            processor.process_video,
            input_video=str(video_path),
            output_video=str(output_path),
            effect=request.effect,
            subjects=request.subjects,
            progress_callback=progress_callback
        )
        
        # Send 100% complete
        if not main_loop.is_closed():
            asyncio.run_coroutine_threadsafe(
                manager.send_progress(job_id, 100, "Processing completed!"),
                main_loop
            )
        
        return {
            "status": "completed",
            "message": "Video processed successfully",
            "job_id": job_id
        }
    except Exception as e:
        print(f"Processing error: {str(e)}")
        import traceback
        traceback.print_exc()
        if not main_loop.is_closed():
            asyncio.run_coroutine_threadsafe(
                manager.send_progress(job_id, -1, f"Error: {str(e)}"),
                main_loop
            )
        return {"status": "error", "error": str(e)}

@app.websocket("/ws/{job_id}")
async def websocket_endpoint(websocket: WebSocket, job_id: str):
    await manager.connect(websocket, job_id)
    try:
        while True:
            # Keep connection alive
            await websocket.receive_text()
    except WebSocketDisconnect:
        manager.disconnect(websocket, job_id)
        
@app.get("/download/{job_id}")
async def download_video(job_id: str):
    """Download processed video"""
    output_file = OUTPUT_DIR / f"{job_id}_output.mp4"
    
    if not output_file.exists():
        return {"error": "Processed video not found"}
    
    return FileResponse(
        path=output_file,
        media_type="video/mp4",
        filename=f"faceoff_{job_id}.mp4"
    )
    