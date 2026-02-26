FaceOff solves a critical problem in video privacy: how do you protect bystander privacy while keeping subjects of interest clearly visible?
Traditional anonymization tools blur all faces (GDPR compliance), but this makes videos unsuitable for:

🚔 Law enforcement body camera footage (need suspect clear, bystanders protected)
🏥 Healthcare training videos (need doctor clear, patients protected)
📰 Journalism interviews (need source clear, location protected)
🎓 Education lectures (need instructor clear, students protected)

The FaceOff Difference
Traditional Tools:

❌ Blur all faces
❌ Automatic detection (error-prone)
❌ One effect: blur only
❌ Desktop software
❌ Expensive licenses ($1,000+)

FaceOff:

✅ Keep subjects clear, blur background
✅ User-controlled selection (precise)
✅ Three effects: blur, pixelate, cartoonify
✅ Cloud-based, accessible anywhere
✅ Free and open-source


✨ Key Features

🎯 Inverse Anonymization: Keep 1-5 subjects clear while anonymizing everything else
🤖 AI-Powered Tracking: SAM 2 (Segment Anything Model 2) for precise subject tracking
🎨 Multiple Effects:

Blur: Gaussian blur for privacy compliance
Pixelate: Digital aesthetic effect
Cartoonify: AI-powered anime-style transformation


⚡ GPU Acceleration: 5-10x faster processing with NVIDIA GPUs
📊 Real-Time Progress: WebSocket-based live updates
☁️ Cloud-Native: Built on Google Cloud Platform
🔒 Automatic Cleanup: Temporary files deleted after processing


🛠 Technology Stack
Frontend

React 18.2 - UI framework
Vite 5.0 - Build tool
Axios - HTTP client
WebSocket API - Real-time updates

Backend

FastAPI 0.104 - Python web framework
Uvicorn 0.24 - ASGI server
Python 3.12 - Runtime

AI/ML

SAM 2 - Video object segmentation (Meta AI)
AnimeGAN2 - Anime style transfer
PyTorch 2.1 - Deep learning framework
CUDA 11.8 - GPU acceleration

Video Processing

FFmpeg 6.0 - Video encoding/decoding
OpenCV 4.8 - Image processing
Pillow 10.0 - Image manipulation

Cloud (GCP)

Compute Engine - GPU-enabled VMs
Cloud Storage - Video storage
Load Balancer - Traffic distribution
Firewall Rules - Security


📋 Prerequisites
Required:

Python 3.12+
Node.js 24+
FFmpeg 6.0+
Git

Optional (for GPU acceleration):

NVIDIA GPU (8GB+ VRAM)
CUDA Toolkit 11.8

Verify installations:
bashpython --version  # 3.12+
node --version    # 24+
ffmpeg -version   # 6.0+
git --version

🚀 Quick Start (Local)
1. Clone Repository
bashgit clone https://github.com/YOUR_USERNAME/faceoff-project.git
cd faceoff-project
2. Setup SAM 2
bash# Clone SAM 2
git clone https://github.com/facebookresearch/segment-anything-2.git sam2

# Download checkpoint (~400MB)
cd sam2/checkpoints
wget https://dl.fbaipublicfiles.com/segment_anything_2/092824/sam2.1_hiera_large.pt
cd ../..
3. Setup AnimeGAN2
bash# Clone AnimeGAN2
git clone https://github.com/TachibanaYoshino/AnimeGANv2.git animegan2-pytorch

# Download weights (~500MB)
cd animegan2-pytorch/weights
wget https://github.com/TachibanaYoshino/AnimeGANv2/releases/download/1.0/face_paint_512_v2.pt
cd ../..
4. Install Backend
```bash
cd backend

# Create virtual environment
python -m venv venv

# Activate virtual environment
# Windows:
venv\Scripts\activate
# macOS/Linux:
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Install SAM 2 Dependencies (Important)
cd ../sam2
pip install -r requirements.txt
cd ../backend

# Create directories
mkdir -p uploads outputs
```
5. Install Frontend
bashcd ../frontend
npm install
6. Run Application
Terminal 1 - Backend:
bashcd backend
# Activate venv if not active
uvicorn app:app --reload --host 0.0.0.0 --port 8000
Terminal 2 - Frontend:
bashcd frontend
npm run dev
Access: Open http://localhost:5173 in your browser

🎬 Usage
Step 1: Upload Video

Select number of subjects to keep clear (1-5)
Choose video file (MP4, AVI, MOV, MKV)
Click "Upload Video"

Step 2: Select Subjects

Click 2 points on first subject in the video
Click "Next Subject" to select additional subjects
Click "Next: Choose Effect" when done

Step 3: Choose Effect

Select effect:

Blur - Gaussian blur (privacy compliance)
Pixelate - Blocky pixelation
Cartoonify - Anime-style transformation


Click "Start Processing"

Step 4: Download

Wait for processing (progress shown in real-time)
Click "Download Video" when complete
Files automatically cleaned up


☁️ Cloud Deployment (GCP)
Prerequisites

GCP account with billing enabled
gcloud CLI installed

Quick Deploy
bash# 1. Set your project
gcloud config set project YOUR_PROJECT_ID

# 2. Create Cloud Storage bucket
gcloud storage buckets create gs://faceoff-videos-UNIQUE_SUFFIX \
    --location=us-central1

# 3. Create VM with GPU
gcloud compute instances create faceoff-vm \
    --zone=us-central1-a \
    --machine-type=n1-standard-8 \
    --accelerator=type=nvidia-tesla-t4,count=1 \
    --maintenance-policy=TERMINATE \
    --boot-disk-size=100GB \
    --image-family=ubuntu-2204-lts \
    --image-project=ubuntu-os-cloud

# 4. Configure firewall
gcloud compute firewall-rules create allow-faceoff \
    --allow=tcp:8000,tcp:5173 \
    --source-ranges=0.0.0.0/0

# 5. SSH into VM
gcloud compute ssh faceoff-vm --zone=us-central1-a

# 6. On VM: Install dependencies
sudo apt update
sudo apt install -y python3.12 python3-pip nodejs npm ffmpeg git

# Install CUDA drivers
curl https://raw.githubusercontent.com/GoogleCloudPlatform/compute-gpu-installation/main/linux/install_gpu_driver.py --output install_gpu_driver.py
sudo python3 install_gpu_driver.py

# 7. Clone and setup project (follow Quick Start steps 1-5)

# 8. Get VM external IP
gcloud compute instances describe faceoff-vm \
    --zone=us-central1-a \
    --format='get(networkInterfaces[0].accessConfigs[0].natIP)'

# 9. Update frontend/src/App.jsx
# Change: const API_URL = 'http://YOUR_VM_EXTERNAL_IP:8000';

# 10. Start services (use nohup for persistence)
cd backend
nohup uvicorn app:app --host 0.0.0.0 --port 8000 &

cd ../frontend
nohup npm run dev -- --host 0.0.0.0 &
```

**Access:** http://YOUR_VM_EXTERNAL_IP:5173

---

## 📁 Project Structure
```
faceoff-project/
├── backend/
│   ├── app.py                    # FastAPI application
│   ├── processor.py              # Video processing logic
│   ├── requirements.txt          # Python dependencies
│   ├── uploads/                  # Temporary uploads
│   └── outputs/                  # Temporary outputs
│
├── frontend/
│   ├── src/
│   │   ├── App.jsx              # Main React component
│   │   ├── App.css              # Styling
│   │   ├── main.jsx             # Entry point
│   │   └── index.css            # Global styles
│   ├── package.json             # Node dependencies
│   └── vite.config.js           # Vite configuration
│
├── sam2/                        # SAM 2 logic
│   ├── checkpoints/             # Model weights
│   ├── sam2/                    # Source code
│   ├── env2/                    # Pre-configured Python environment (git-ignored)
│   └── requirements.txt         # Dependencies for SAM 2
│
├── animegan2-pytorch/           # AnimeGAN2 (clone separately)
│   └── weights/                 # Model weights
│
├── README.md                    # This file
├── .gitignore                   # Ignored files
└── LICENSE                      # MIT License

🔌 API Documentation
Once the backend is running, visit:

Interactive API Docs: http://localhost:8000/docs
Alternative Docs: http://localhost:8000/redoc

Key Endpoints
POST /upload - Upload video
bashcurl -X POST "http://localhost:8000/upload" \
  -F "file=@video.mp4"
GET /frame/{job_id} - Get first frame
bashcurl "http://localhost:8000/frame/abc-123-def" \
  --output frame.jpg
POST /process/{job_id} - Start processing
bashcurl -X POST "http://localhost:8000/process/abc-123-def" \
  -H "Content-Type: application/json" \
  -d '{
    "effect": "blur",
    "subjects": [[[100, 200], [150, 250]]]
  }'
GET /download/{job_id} - Download result
bashcurl "http://localhost:8000/download/abc-123-def" \
  --output processed.mp4
WS /ws/{job_id} - WebSocket progress
javascriptconst ws = new WebSocket('ws://localhost:8000/ws/abc-123-def');
ws.onmessage = (event) => {
    const data = JSON.parse(event.data);
    console.log(`Progress: ${data.progress}%`);
};

⚙️ Configuration
Backend Configuration
Edit backend/app.py:
python# CORS settings
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Change in production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# File size limits
MAX_FILE_SIZE = 500 * 1024 * 1024  # 500 MB
Frontend Configuration
Edit frontend/src/App.jsx:
javascript// API endpoint
const API_URL = 'http://localhost:8000';  // Change for production

// WebSocket endpoint
const ws = new WebSocket(`ws://localhost:8000/ws/${jobId}`);
Environment Variables (Optional)
Create .env files:
backend/.env:
envGCP_PROJECT_ID=your-project-id
GCS_BUCKET_NAME=faceoff-videos
frontend/.env:
envVITE_API_URL=http://localhost:8000

🐛 Troubleshooting
Backend won't start
Error: ModuleNotFoundError: No module named 'sam2'
Solution:
bash# Ensure SAM 2 paths are correct
cd faceoff-project
ls sam2/sam2/build_sam.py  # Should exist

# Reinstall dependencies
cd backend
pip install -r requirements.txt --force-reinstall
Frontend can't connect to backend
Error: Network Error or CORS policy errors
Solution:
bash# Check backend is running
curl http://localhost:8000
# Should return: {"message":"FaceOff Backend is running!"}

# Check CORS settings in backend/app.py
# Ensure allow_origins includes your frontend URL
GPU not detected
Error: CUDA available: False
Solution:
bash# Check GPU
nvidia-smi

# Check PyTorch CUDA
python -c "import torch; print(torch.cuda.is_available())"

# Reinstall PyTorch with CUDA
pip install torch torchvision --index-url https://download.pytorch.org/whl/cu118
FFmpeg errors
Error: ffmpeg: command not found
Solution:
bash# Install FFmpeg
# Ubuntu/Debian:
sudo apt install ffmpeg

# macOS:
brew install ffmpeg

# Windows:
# Download from https://ffmpeg.org/download.html
Out of memory
Error: CUDA out of memory
Solution:

Process smaller videos
Reduce number of concurrent processes
Use a GPU with more VRAM
Switch to CPU mode (slower but works)


📊 Performance
Processing Times (720p, 30fps)
Video LengthGPU (T4)CPU (8 cores)Speedup10 seconds45 sec6 min8x30 seconds2 min15 min7.5x1 minute3.5 min28 min8x5 minutes18 min2+ hours6.7x
Resource Requirements
Minimum:

CPU: 4 cores
RAM: 8 GB
Storage: 50 GB
GPU: None (CPU mode)

Recommended:

CPU: 8+ cores
RAM: 16 GB
Storage: 100 GB
GPU: NVIDIA T4 or better (8GB+ VRAM)


🤝 Contributing
We welcome contributions! Please follow these steps:

Fork the repository
Create a feature branch: git checkout -b feature/amazing-feature
Commit changes: git commit -m 'Add amazing feature'
Push to branch: git push origin feature/amazing-feature
Open a Pull Request

Contribution Guidelines

Follow PEP 8 for Python code
Use ESLint for JavaScript code
Write clear commit messages
Add tests for new features
Update documentation


🐞 Known Issues

 Processing very long videos (>10 minutes) may timeout
 WebSocket connections can drop on unstable networks
 AnimeGAN2 cartoonify effect is slower than blur/pixelate
 Mobile browser support is limited (desktop recommended)


🗺 Roadmap
Short-term (v1.1)

 Batch processing (multiple videos)
 Resume capability for long videos
 Quality settings (speed vs quality trade-off)
 Effect preview (10-second sample)

Medium-term (v2.0)

 Pub/Sub queue for better scalability
 Cloud Run for stateless endpoints
 Kubernetes deployment
 Multi-region support

Long-term (v3.0)

 Automatic subject detection (optional)
 Mobile app (iOS/Android)
 Real-time streaming support
 API commercialization


📄 License
This project is licensed under the MIT License - see the LICENSE file for details.

👥 Team
CS 5333 - Cloud Computing
Fall 2025

Dhruv Donga - Backend Development & ML Integration
Mitali Mayani - Frontend Development & UI/UX Design
Het Desai - Cloud Infrastructure & DevOps


🙏 Acknowledgments

Meta AI Research - SAM 2 model
Tachibanayoshino - AnimeGAN2 implementation
FastAPI - Modern Python web framework
React Team - Frontend framework
Google Cloud Platform - Cloud infrastructure


📚 References

SAM 2 Paper
AnimeGAN2 Repository
FastAPI Documentation
React Documentation
GCP Documentation