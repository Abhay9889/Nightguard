"""
NightGuard AI — YOLOv8 Object Detection System

Provides single-scale and multi-scale real-time object detection using YOLOv8n.
Includes custom IoU-based deduplication and professional visualization styling.
"""

from __future__ import annotations

import logging
import threading
from typing import Any, Optional

import cv2
import numpy as np

logger = logging.getLogger("nightguard.detection")

# Class categories
HUMAN_CLASSES = {0}  # person in COCO
VEHICLE_CLASSES = {1, 2, 3, 5, 7}  # bicycle, car, motorcycle, bus, truck
ANIMAL_CLASSES = {14, 15, 16, 17, 18, 19, 20, 21, 22, 23}  # bird, cat, dog, horse, sheep, cow, elephant, bear, zebra, giraffe


class YOLODetector:
    """YOLOv8 Nano detector with multi-scale inference and deduplication."""

    _instance: Optional[YOLODetector] = None
    _lock = threading.Lock()

    def __init__(self, model_name: str = "yolov8n.pt") -> None:
        self.model_name = model_name
        self.model: Any = None
        self._init_lock = threading.Lock()
        # Ultralytics/PyTorch model instances are not safe to drive from more
        # than one request thread at once.  Live video and upload analysis can
        # legitimately run concurrently, so serialize just the prediction.
        self._inference_lock = threading.Lock()
        self.names: dict[int, str] = {}
        self._ensure_model()

    def _ensure_model(self) -> None:
        """Lazy load or initialize YOLO model safely."""
        if self.model is None:
            with self._init_lock:
                if self.model is None:
                    try:
                        from ultralytics import YOLO

                        logger.info(f"Loading YOLOv8 model ({self.model_name})...")
                        self.model = YOLO(self.model_name)
                        # Extract class names
                        if hasattr(self.model, "names") and self.model.names:
                            self.names = self.model.names
                        logger.info("YOLOv8 model loaded successfully.")
                    except Exception as e:
                        logger.error(f"Error initializing YOLOv8: {e}")
                        self.model = None

    def get_category(self, class_id: int) -> str:
        """Classify COCO class ID into broad surveillance category."""
        if class_id in HUMAN_CLASSES:
            return "human"
        elif class_id in VEHICLE_CLASSES:
            return "vehicle"
        elif class_id in ANIMAL_CLASSES:
            return "animal"
        return "object"

    def detect(self, frame: np.ndarray, confidence: float = 0.45) -> list[dict[str, Any]]:
        """Run single-scale YOLOv8 object detection on a frame."""
        self._ensure_model()
        if self.model is None or frame is None or frame.size == 0:
            return []

        try:
            # Run inference; verbose=False keeps stdout clean
            with self._inference_lock:
                results = self.model.predict(
                    source=frame,
                    conf=confidence,
                    verbose=False,
                    device="cpu",
                )
            detections: list[dict[str, Any]] = []

            for r in results:
                boxes = r.boxes
                if boxes is None:
                    continue
                for box in boxes:
                    cls_id = int(box.cls[0].item())
                    conf = float(box.conf[0].item())
                    coords = [int(v) for v in box.xyxy[0].tolist()]  # [x1, y1, x2, y2]
                    class_name = self.names.get(cls_id, str(cls_id))
                    category = self.get_category(cls_id)

                    detections.append(
                        {
                            "class_id": cls_id,
                            "class_name": class_name,
                            "confidence": round(conf, 3),
                            "bbox": coords,  # [x1, y1, x2, y2]
                            "category": category,
                        }
                    )
            return detections
        except Exception as e:
            logger.error(f"Detection inference error: {e}")
            return []

    def detect_multi_scale(
        self,
        frame: np.ndarray,
        confidence: float = 0.45,
        upscale_factor: float = 1.4,
        iou_threshold: float = 0.45,
    ) -> list[dict[str, Any]]:
        """Run detection at original resolution and 1.4x bicubic-upscaled frame,

        then merge and deduplicate results using IoU threshold.
        """
        if frame is None or frame.size == 0:
            return []

        # 1. Inference on original frame
        det_original = self.detect(frame, confidence=confidence)

        # 2. Upscale frame using bicubic interpolation for small-object resolution
        h, w = frame.shape[:2]
        new_w, new_h = int(w * upscale_factor), int(h * upscale_factor)
        upscaled_frame = cv2.resize(frame, (new_w, new_h), interpolation=cv2.INTER_CUBIC)

        # 3. Inference on upscaled frame
        det_upscaled = self.detect(upscaled_frame, confidence=confidence)

        # 4. Map upscaled bounding boxes back to original coordinate system
        mapped_upscaled: list[dict[str, Any]] = []
        for det in det_upscaled:
            x1, y1, x2, y2 = det["bbox"]
            orig_bbox = [
                int(x1 / upscale_factor),
                int(y1 / upscale_factor),
                int(x2 / upscale_factor),
                int(y2 / upscale_factor),
            ]
            # Clip within original image boundaries
            orig_bbox[0] = max(0, min(orig_bbox[0], w - 1))
            orig_bbox[1] = max(0, min(orig_bbox[1], h - 1))
            orig_bbox[2] = max(0, min(orig_bbox[2], w))
            orig_bbox[3] = max(0, min(orig_bbox[3], h))

            mapped_det = dict(det)
            mapped_det["bbox"] = orig_bbox
            mapped_upscaled.append(mapped_det)

        # 5. Merge candidates & apply IoU deduplication
        all_detections = det_original + mapped_upscaled
        return self._deduplicate_detections(all_detections, iou_threshold=iou_threshold)

    def _compute_iou(self, box1: list[int], box2: list[int]) -> float:
        """Compute Intersection-over-Union (IoU) between two [x1, y1, x2, y2] boxes."""
        xA = max(box1[0], box2[0])
        yA = max(box1[1], box2[1])
        xB = min(box1[2], box2[2])
        yB = min(box1[3], box2[3])

        inter_width = max(0, xB - xA)
        inter_height = max(0, yB - yA)
        inter_area = inter_width * inter_height

        if inter_area == 0:
            return 0.0

        box1_area = max(0, box1[2] - box1[0]) * max(0, box1[3] - box1[1])
        box2_area = max(0, box2[2] - box2[0]) * max(0, box2[3] - box2[1])
        union_area = float(box1_area + box2_area - inter_area)

        if union_area <= 0:
            return 0.0
        return inter_area / union_area

    def _deduplicate_detections(
        self,
        detections: list[dict[str, Any]],
        iou_threshold: float = 0.45,
    ) -> list[dict[str, Any]]:
        """Non-Maximum Suppression (NMS) style deduplication keeping highest confidence."""
        if not detections:
            return []

        # Sort descending by confidence score
        sorted_dets = sorted(detections, key=lambda d: d.get("confidence", 0.0), reverse=True)
        kept_detections: list[dict[str, Any]] = []

        for det in sorted_dets:
            discard = False
            for kept in kept_detections:
                # Deduplicate if same class (or category) and overlapping above threshold
                if det["class_id"] == kept["class_id"]:
                    iou = self._compute_iou(det["bbox"], kept["bbox"])
                    if iou >= iou_threshold:
                        discard = True
                        break
            if not discard:
                kept_detections.append(det)

        return kept_detections

    def draw_detections(
        self,
        frame: np.ndarray,
        detections: list[dict[str, Any]],
    ) -> np.ndarray:
        """Draw surveillance-grade bounding boxes and labels onto the frame.

        Green (#00FF88) for human detections,
        Orange (#FF8800) for other detected objects.
        """
        if frame is None or frame.size == 0 or not detections:
            return frame

        annotated = frame.copy()

        # Colors in BGR
        # Green: #00FF88 -> BGR (136, 255, 0)
        COLOR_HUMAN = (136, 255, 0)
        # Orange: #FF8800 -> BGR (0, 136, 255)
        COLOR_OTHER = (0, 136, 255)

        for det in detections:
            x1, y1, x2, y2 = det["bbox"]
            is_human = det.get("category") == "human"
            color = COLOR_HUMAN if is_human else COLOR_OTHER

            # Bounding box
            cv2.rectangle(annotated, (x1, y1), (x2, y2), color, 2)

            # Modern corner accents
            corner_len = min(16, max(6, (x2 - x1) // 6), max(6, (y2 - y1) // 6))
            cv2.line(annotated, (x1, y1), (x1 + corner_len, y1), color, 3)
            cv2.line(annotated, (x1, y1), (x1, y1 + corner_len), color, 3)
            cv2.line(annotated, (x2, y1), (x2 - corner_len, y1), color, 3)
            cv2.line(annotated, (x2, y1), (x2, y1 + corner_len), color, 3)
            cv2.line(annotated, (x1, y2), (x1 + corner_len, y2), color, 3)
            cv2.line(annotated, (x1, y2), (x1, y2 - corner_len), color, 3)
            cv2.line(annotated, (x2, y2), (x2 - corner_len, y2), color, 3)
            cv2.line(annotated, (x2, y2), (x2, y2 - corner_len), color, 3)

            # Label text
            cls_name = det.get("class_name", "object")
            conf_pct = int(det.get("confidence", 0.0) * 100)
            label = f"{cls_name.upper()} {conf_pct}%"

            font = cv2.FONT_HERSHEY_SIMPLEX
            font_scale = 0.45
            thickness = 1
            (label_w, label_h), baseline = cv2.getTextSize(label, font, font_scale, thickness)

            # Badge background above or inside box
            label_y = max(y1 - 6, label_h + 6)
            cv2.rectangle(
                annotated,
                (x1, label_y - label_h - 4),
                (x1 + label_w + 8, label_y + baseline),
                (15, 23, 42),  # dark background (#0f172a)
                cv2.FILLED,
            )
            cv2.rectangle(
                annotated,
                (x1, label_y - label_h - 4),
                (x1 + label_w + 8, label_y + baseline),
                color,
                1,
            )
            # Text inside badge
            cv2.putText(
                annotated,
                label,
                (x1 + 4, label_y - 2),
                font,
                font_scale,
                (255, 255, 255),
                thickness,
                cv2.LINE_AA,
            )

        return annotated


# Singleton getter
_detector_instance: Optional[YOLODetector] = None
_detector_lock = threading.Lock()


def get_detector() -> YOLODetector:
    """Return the global YOLODetector singleton."""
    global _detector_instance
    if _detector_instance is None:
        with _detector_lock:
            if _detector_instance is None:
                _detector_instance = YOLODetector()
    return _detector_instance
