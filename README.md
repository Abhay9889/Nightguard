**CONTENTS** [Key Features](#features)[Technology Stack](#stack)[Directory Structure](#tree)[Running the App](#run)

# NightGuard AIADVANCED SURVEILLANCE & THREAT ASSESSMENT

*python*3.13 *FastAPI*backend *YOLOv8n*detection *OpenCV*vision *stream*SSE · MJPEG

**NightGuard AI** is a commercial-grade, intelligent surveillance and threat assessment application for real-time video monitoring, human and object identification, low-light night-vision enhancement, motion tracking and automated security incident alerts.

## Key Features

### *01*Real-Time Surveillance & Live Video HUD

- High-performance **MJPEG streaming** with hardware webcam discovery and automatic fallback simulation feed.
- Low-latency overlay: camera ID, recording indicator, vision-mode watermark and timecode.
- Controls: Start, Stop, Screenshot, Vision Mode selection and Bounding Box toggle.

### *02*Multi-Scale YOLOv8 Nano Detection

- Powered by **Ultralytics YOLOv8n**, tuned for low CPU overhead and edge deployment.

① Native pass② 1.4× bicubic upscale③ Box projection④ IoU dedup @ 0.45

- `#00FF88` humans (`person`)
- `#FF8800` vehicles, animals and objects

### *03*Low-Light Night Vision Pipeline

BGR → LABCLAHE on LGamma LUTBilateral denoise

- Modes: **Auto** (brightness \< 85), **Force Night** and **Day**.
- Interactive before / after comparison slider in the Media Library.

### *04*Background Subtraction Motion Detection

- OpenCV **MOG2** subtractor with cyan regions and “MOTION” badges.
- Motion area metrics, contour noise filtering and historical event log.

### *05*Human Detection & Threat Incident Engine

- Alerts fire **only for human entities**, preventing false alarms from objects.
- Timestamped annotated JPEG snapshots archived in `data/alerts/`, with a 25-second cooldown.
- Real-time push via SSE at `/api/alerts/stream`, no page refresh.
- Background daemon thread opens Gmail compose to `xx@gmail.com` and uses **PyAutoGUI** to fill and send the incident report; every send is logged to `email_records.log`.

### *06*Three-State Classification Reporting

- **Human Detected** — count, boxes, alert snapshot.
- **Non-Human Only** — objects logged with confidence; alerts suppressed.
- **Empty Scene** — perimeter clear. One-click JSON export.

### *07*Forensic Media Analysis & Upload Zone

- Drag-and-drop images and prerecorded video for a real-time forensic scan, detection breakdown and processed-frame download.

## Technology Stack

| Layer | Technology |
| --- | --- |
| Backend Framework | FastAPI (Python 3.13) |
| Server Engine | Uvicorn ASGI |
| Object Detection | YOLOv8n (Ultralytics & PyTorch) |
| Computer Vision | OpenCV, NumPy |
| Desktop Operations | PyAutoGUI |
| Frontend UI | HTML5, CSS3, Vanilla JS SPA |
| Real-time Push | Server-Sent Events & MJPEG |

## Directory Structure

```

```

## Running the Application

1 · start the server

```

```

2 · open the dashboard

```

```

NIGHTGUARD AI · PERIMETER SECURE
