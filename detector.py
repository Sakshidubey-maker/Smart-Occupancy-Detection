import logging
import cv2
from ultralytics import YOLO
import config

logger = logging.getLogger("detector")


class PersonDetector:
    PERSON_CLASS_ID = 0  # COCO class 0 = "person"

    def __init__(self, model_path=None):
        model_path = model_path or config.MODEL_PATH
        logger.info("Loading detection model: %s", model_path)
        self.model = YOLO(model_path)

    def detect_and_count(self, frame):
        results = self.model(frame, verbose=False)[0]
        person_count = 0

        for box in results.boxes:
            cls_id = int(box.cls[0])
            conf = float(box.conf[0])

            if cls_id == self.PERSON_CLASS_ID and conf >= config.CONFIDENCE_THRESHOLD:
                person_count += 1
                x1, y1, x2, y2 = map(int, box.xyxy[0])
                cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 255, 0), 2)
                cv2.putText(frame, f"Person {conf:.2f}", (x1, y1 - 10),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 2)

        return frame, person_count