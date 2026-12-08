# NightGuard AI — Advanced Surveillance & Threat Assessment

**NightGuard AI** is a commercial-grade, intelligent surveillance and threat assessment application engineered for real-time video monitoring, human and object identification, low-light night-vision enhancement, motion tracking, and automated security incident alerts.

---

## Key Features

### 1. Real-Time Surveillance & Live Video HUD
- High-performance **MJPEG video streaming** with hardware webcam discovery and automatic fallback simulation feed.
- Low-latency overlay with camera ID, recording indicator, vision mode watermark, and timecode.
- Real-time controls: Start, Stop, Screenshot capture, Vision Mode selection, and Bounding Box toggling.

### 2. Multi-Scale YOLOv8 Nano AI Detection
- Powered by **Ultralytics YOLOv8n** optimized for low CPU overhead and edge deployment.
- **Multi-Scale Inference Architecture**:
  1. Primary inference at native frame resolution.
  2. Secondary inference on a 1.4x bicubic-upscaled frame to identify distant or small objects.
  3. Bounding-box coordinate mapping and projection.
  4. Custom **IoU-based deduplication (threshold: 0.45)** to prevent duplicate bounding boxes.
- **Color-Coded Classification**:
  - **Green (`#00FF88`)**: Human detections (`person`).
  - **Orange (`#FF8800`)**: Vehicles (`car`, `bicycle`, `bus`, `truck`), animals, and objects.

### 3. Low-Light Night Vision Enhancement Pipeline
- Multi-stage image processing implemented with **OpenCV & NumPy**:
  1. **Color Space Conversion**: BGR to LAB color space.
  2. **CLAHE**: Contrast Limited Adaptive Histogram Equalization on the Luminance ($L$) channel.
  3. **Gamma Correction**: Dynamic shadow lift using exponential look-up tables.
  4. **Denoising**: Bilateral filter preserving sharp detection edges while removing sensor noise.
- Modes: **Auto Mode** (triggers if scene brightness $< 85$), **Force Night Mode**, and **Day Mode**.
- Interactive **Before / After Comparison Slider** in the Media Library.

### 4. Background Subtraction Motion Detection
- Real-time motion tracking using OpenCV **MOG2 Background Subtractor**.
- Dynamic bounding regions rendered in **Cyan (`#00FFFF`)** with "MOTION" badges.
- Motion area metric tracking, contour noise filtering, and historical event log.

### 5. Automated Human Detection & Threat Incident Engine
- Generates security alerts **strictly when human entities are detected** (preventing false alarms from non-human objects).
- Timestamped annotated JPEG snapshot archived in `data/alerts/`.
- 25-second cooldown window to prevent continuous duplicate alerts.
- **Server-Sent Events (SSE)** endpoint (`/api/alerts/stream`) delivering real-time incident notifications to the dashboard without page refreshes.
- **Background Daemon Thread Automation**:
  - Automatically spawns a detached daemon thread upon human detection.
  - Opens a new tab in the operator's existing browser and opens Gmail compose addressed to **`xx@gmail.com`**.
  - Uses **PyAutoGUI** to enter the recipient and subject, paste the recorded incident activity, and issue Gmail's send shortcut.
  - Logs every email record to `data/alerts/email_records.log`.

### 6. Three-State Classification Reporting
- **State 1: Human Detected**: Human count, bounding boxes, automated alert snapshot.
- **State 2: Non-Human Objects Only**: Objects & vehicles logged with confidence scores; alerts suppressed.
- **State 3: Empty Scene**: Perimeter clear message.
- One-click **JSON report export**.

### 7. Forensic Media Analysis & Upload Zone
- Drag-and-drop file upload for images and prerecorded video.
- Real-time forensic scan with detection breakdown and download of processed frames.

---

## Technology Stack

| Layer | Technology |
|---|---|
| **Backend Framework** | FastAPI (Python 3.13) |
| **Server Engine** | Uvicorn ASGI Server |
| **Object Detection** | YOLOv8n (Ultralytics & PyTorch) |
| **Computer Vision** | OpenCV (`opencv-python`), NumPy |
| **Desktop Operations** | PyAutoGUI |
| **Frontend UI** | HTML5, CSS3 (Surveillance Dark Theme), Vanilla JavaScript SPA |
| **Real-time Push** | Server-Sent Events (SSE) & MJPEG Streaming |

---

## Directory Structure

```
NightGuard/
├── backend/
│   ├── main.py                  # FastAPI entry point & lifespan
│   ├── config/
│   │   └── settings.py          # Centralized configuration singleton
│   ├── services/
│   │   └── camera.py            # OpenCV VideoCapture manager
│   ├── detection/
│   │   └── yolo_detector.py     # YOLOv8n multi-scale inference & dedup
│   ├── enhancement/
│   │   └── night_vision.py      # CLAHE + Gamma + Denoising pipeline
│   ├── motion/
│   │   └── detector.py          # OpenCV MOG2 motion detection
│   ├── alerts/
│   │   └── manager.py           # Human incident alert manager & cooldown
│   ├── routes/
│   │   ├── camera.py            # Stream & device endpoints
│   │   ├── detection.py         # AI detection analysis routes
│   │   ├── enhancement.py       # Low-light enhancement routes
│   │   ├── motion.py            # Motion tracking routes
│   │   ├── alerts.py            # Incident management & SSE stream
│   │   ├── reports.py           # Log & summary reports
│   │   ├── upload.py            # Media forensic upload routes
│   │   └── settings.py          # Configuration routes
│   └── utils/
│       ├── image_utils.py       # JPEG encoding & resizing
│       └── file_utils.py        # Storage directory management
├── static/
│   ├── index.html               # Single-page dashboard shell
│   ├── css/
│   │   └── style.css            # Dark surveillance theme styling
│   ├── js/
│   │   └── app.js               # Client router, stream HUD, SSE client
│   └── assets/                  # Demo assets & comparison images
├── data/
│   ├── alerts/                  # Incident snapshot storage
│   ├── processed/               # Forensic output storage
│   └── uploads/                 # Uploaded media staging
└── yolov8n.pt                   # YOLOv8 Nano pre-trained weights
```

---

## Running the Application

### 1. Start the Server
```bash
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --reload
```

### 2. Access the Dashboard
Open your browser and navigate to:
```
http://127.0.0.1:8000
```
