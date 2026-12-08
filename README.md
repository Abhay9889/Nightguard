<div align="center">

<img src="assets/banner.svg" alt="NightGuard AI — Advanced Surveillance & Threat Assessment" width="100%"/>

<a href="#"><img src="https://readme-typing-svg.demolab.com?font=JetBrains+Mono&weight=600&size=20&pause=1200&color=00FF88&center=true&vCenter=true&width=720&lines=Real-time+YOLOv8+human+%26+object+detection;Sees+in+the+dark+with+CLAHE+%2B+Gamma+%2B+Denoise;Human-only+threat+alerts+pushed+live+over+SSE;Built+for+the+edge+%E2%80%94+runs+on+CPU" alt="Typing animation"/></a>

<br/>

![Python](https://img.shields.io/badge/Python-3.13-00FF88?style=for-the-badge&logo=python&logoColor=white&labelColor=0d1117)
![FastAPI](https://img.shields.io/badge/FastAPI-Backend-00FFFF?style=for-the-badge&logo=fastapi&logoColor=white&labelColor=0d1117)
![YOLOv8](https://img.shields.io/badge/YOLOv8n-Detection-FF8800?style=for-the-badge&logo=yolo&logoColor=white&labelColor=0d1117)
![OpenCV](https://img.shields.io/badge/OpenCV-Vision-00FF88?style=for-the-badge&logo=opencv&logoColor=white&labelColor=0d1117)
![PyTorch](https://img.shields.io/badge/PyTorch-Inference-FF8800?style=for-the-badge&logo=pytorch&logoColor=white&labelColor=0d1117)
![SSE](https://img.shields.io/badge/SSE_%C2%B7_MJPEG-Realtime-00FFFF?style=for-the-badge&labelColor=0d1117)

**[Features](#-key-features) · [Architecture](#-architecture) · [Tech Stack](#-technology-stack) · [Structure](#-directory-structure) · [Quick Start](#-quick-start)**

</div>

---

**NightGuard AI** is a commercial-grade, intelligent surveillance and threat assessment application engineered for real-time video monitoring, human and object identification, low-light night-vision enhancement, motion tracking and automated security incident alerts.

<table>
<tr>
<td align="center">🎯<br/><b>Multi-Scale</b><br/><sub>YOLOv8n · 1.4× pass</sub></td>
<td align="center">🌙<br/><b>Night Vision</b><br/><sub>Auto below brightness 85</sub></td>
<td align="center">🏃<br/><b>Motion</b><br/><sub>MOG2 subtraction</sub></td>
<td align="center">🚨<br/><b>Human-Only Alerts</b><br/><sub>25 s cooldown · SSE</sub></td>
</tr>
</table>

## ✨ Key Features

<details open>
<summary><b>🎥 1 · Real-Time Surveillance & Live Video HUD</b></summary>

- High-performance **MJPEG video streaming** with hardware webcam discovery and automatic fallback simulation feed.
- Low-latency overlay with camera ID, recording indicator, vision-mode watermark and timecode.
- Real-time controls: **Start**, **Stop**, **Screenshot**, **Vision Mode** selection and **Bounding Box** toggle.
</details>

<details open>
<summary><b>🎯 2 · Multi-Scale YOLOv8 Nano AI Detection</b></summary>

Powered by **Ultralytics YOLOv8n**, optimized for low CPU overhead and edge deployment.

```mermaid
flowchart LR
    A[📷 Frame] --> B[Native-resolution inference]
    A --> C[1.4× bicubic upscale] --> D[Small / distant object inference]
    D --> E[Project boxes back to frame]
    B --> F{IoU dedup<br/>threshold 0.45}
    E --> F --> G[✅ Final detections]
```

| Color | Hex | Classes |
|:---:|:---:|---|
| 🟩 | `#00FF88` | Humans (`person`) |
| 🟧 | `#FF8800` | Vehicles (`car`, `bicycle`, `bus`, `truck`), animals, objects |
</details>

<details open>
<summary><b>🌙 3 · Low-Light Night Vision Enhancement</b></summary>

Multi-stage pipeline built with **OpenCV & NumPy**:

```mermaid
flowchart LR
    A[BGR frame] --> B[LAB color space] --> C[CLAHE on L channel] --> D[Gamma correction LUT] --> E[Bilateral denoise] --> F[🌟 Enhanced frame]
```

- **Modes:** `Auto` (triggers when scene brightness < 85) · `Force Night` · `Day`
- Interactive **Before / After comparison slider** in the Media Library.
</details>

<details>
<summary><b>🏃 4 · Background Subtraction Motion Detection</b></summary>

- Real-time motion tracking with OpenCV **MOG2 Background Subtractor**.
- Dynamic regions rendered in **cyan** (`#00FFFF`) with `MOTION` badges.
- Motion area metrics, contour noise filtering and historical event log.
</details>

<details>
<summary><b>🚨 5 · Human Detection & Threat Incident Engine</b></summary>

```mermaid
sequenceDiagram
    participant Cam as 📷 Camera
    participant AI as 🎯 YOLOv8n
    participant AM as 🚨 Alert Manager
    participant UI as 🖥️ Dashboard
    participant D as ⚙️ Daemon Thread
    Cam->>AI: Frame
    AI->>AM: person detected
    AM->>AM: Cooldown check (25 s)
    AM->>AM: Save annotated JPEG → data/alerts/
    AM-->>UI: SSE /api/alerts/stream
    AM->>D: Spawn detached thread
    D->>D: Gmail compose via PyAutoGUI → send
    D->>D: Append data/alerts/email_records.log
```

- Alerts fire **strictly for human entities**, preventing false alarms from non-human objects.
- Timestamped annotated snapshot archived in `data/alerts/`, with a **25-second cooldown**.
- **Server-Sent Events** at `/api/alerts/stream` push incidents to the dashboard without refresh.
- A background daemon thread opens Gmail compose in the operator's browser addressed to `xx@gmail.com`, uses **PyAutoGUI** to fill recipient, subject and incident details, and sends it. Every email is logged to `data/alerts/email_records.log`.
</details>

<details>
<summary><b>📊 6 · Three-State Classification Reporting</b></summary>

| State | Condition | Behavior |
|:---:|---|---|
| 🟢 **1** | Human detected | Human count, bounding boxes, automated alert snapshot |
| 🟠 **2** | Non-human objects only | Objects & vehicles logged with confidence; alerts suppressed |
| ⚪ **3** | Empty scene | Perimeter clear message |

One-click **JSON report export**.
</details>

<details>
<summary><b>🔬 7 · Forensic Media Analysis & Upload Zone</b></summary>

- Drag-and-drop upload for images and prerecorded video.
- Real-time forensic scan with detection breakdown and processed-frame download.
</details>

## 🏗️ Architecture

```mermaid
flowchart TB
    subgraph Client["🖥️ Frontend SPA"]
        HUD[Stream HUD] ~~~ SSEC[SSE Client] ~~~ UP[Upload Zone]
    end
    subgraph Server["⚡ FastAPI + Uvicorn"]
        R[Routes] --> CAM[Camera Service]
        CAM --> NV[Night Vision] --> YOLO[YOLOv8n Detector]
        CAM --> MOT[MOG2 Motion]
        YOLO --> ALR[Alert Manager]
    end
    Client <-->|MJPEG · REST · SSE| R
    ALR --> FS[(data/alerts)]
```

## 🧰 Technology Stack

| Layer | Technology |
|---|---|
| **Backend Framework** | FastAPI (Python 3.13) |
| **Server Engine** | Uvicorn ASGI Server |
| **Object Detection** | YOLOv8n (Ultralytics & PyTorch) |
| **Computer Vision** | OpenCV (`opencv-python`), NumPy |
| **Desktop Operations** | PyAutoGUI |
| **Frontend UI** | HTML5, CSS3 (Surveillance Dark Theme), Vanilla JavaScript SPA |
| **Real-time Push** | Server-Sent Events (SSE) & MJPEG Streaming |

## 📁 Directory Structure

```text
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
│   ├── css/style.css            # Dark surveillance theme styling
│   ├── js/app.js                # Client router, stream HUD, SSE client
│   └── assets/                  # Demo assets & comparison images
├── data/
│   ├── alerts/                  # Incident snapshot storage
│   ├── processed/               # Forensic output storage
│   └── uploads/                 # Uploaded media staging
└── yolov8n.pt                   # YOLOv8 Nano pre-trained weights
```

## 🚀 Quick Start

**1 · Install dependencies**
```bash
pip install fastapi uvicorn ultralytics opencv-python numpy pyautogui
```

**2 · Start the server**
```bash
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --reload
```

**3 · Open the dashboard**
```text
http://127.0.0.1:8000
```

---

<div align="center">

<sub>🛡️ <b>NightGuard AI</b> · Perimeter secure.</sub>

</div>
