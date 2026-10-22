import cv2
import numpy as np

def assess_image_quality(img, net=None, conf_thresh=0.5):
    """
    Evaluates image quality based on blur, brightness, face count, size, and boundaries.
    Returns (metrics_dict, cropped_face).
    """
    if img is None:
        return {"status": "FAIL", "reason": "Invalid image"}, None

    h, w = img.shape[:2]
    img_area = h * w

    # 1. Brightness Assessment
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    mean_brightness = np.mean(gray)
    if mean_brightness < 40:
        brightness_status = "Too Dark"
    elif mean_brightness > 220:
        brightness_status = "Too Bright"
    else:
        brightness_status = "Normal"

    # 2. Provisional blur metric.  The final gate is deliberately evaluated
    # on the detected face crop below: a smooth wall/background should not
    # make an otherwise sharp face fail enrollment.
    blur_score = cv2.Laplacian(gray, cv2.CV_64F).var()

    # 3. Face Count Validation
    face_boxes = []
    if net is not None:
        blob = cv2.dnn.blobFromImage(img, 1.0, (300, 300), (104.0, 177.0, 123.0))
        net.setInput(blob)
        detections = net.forward()
        idxs = np.where(detections[0, 0, :, 2] >= conf_thresh)[0]
        for i in idxs:
            box = detections[0, 0, i, 3:7] * np.array([w, h, w, h])
            face_boxes.append(box.astype(int))
    else:
        haar = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
        faces = haar.detectMultiScale(gray, 1.1, 5, minSize=(60, 60))
        for (x, y, fw, fh) in faces:
            face_boxes.append([x, y, x+fw, y+fh])

    face_count = len(face_boxes)
    
    metrics = {
        "blur_score": float(blur_score),
        "brightness_score": float(mean_brightness),
        "face_size_score": 0.0,
        "face_count": face_count,
        "quality_score": 0,
        "status": "PASS",
        "reason": None
    }

    if face_count == 0:
        metrics.update({"status": "FAIL", "reason": "No faces detected"})
        return metrics, None
    elif face_count > 1:
        metrics.update({"status": "FAIL", "reason": "Multiple faces detected"})
        return metrics, None

    x1, y1, x2, y2 = face_boxes[0]

    # 4. Face Boundary Validation
    if x1 < 0 or y1 < 0 or x2 > w or y2 > h:
        metrics.update({"status": "FAIL", "reason": "Face partially outside frame"})
        return metrics, None

    # Safe crop coordinates
    x1, y1 = max(0, x1), max(0, y1)
    x2, y2 = min(w, x2), min(h, y2)
    
    # Blur must be judged on the biometric subject, not the entire frame.
    face_gray = gray[y1:y2, x1:x2]
    if face_gray.size == 0:
        metrics.update({"status": "FAIL", "reason": "Invalid face crop"})
        return metrics, None
    blur_score = cv2.Laplacian(face_gray, cv2.CV_64F).var()
    metrics["blur_score"] = float(blur_score)
    blur_status = "FAIL" if blur_score < 100 else "PASS"

    # 5. Face Size Validation (must be at least 5% of frame)
    face_area = (x2 - x1) * (y2 - y1)
    face_size_pct = (face_area / img_area) * 100
    metrics["face_size_score"] = float(face_size_pct)
    
    if face_size_pct < 5.0:
        metrics.update({"status": "FAIL", "reason": f"Face too small ({face_size_pct:.1f}% of frame)"})
        return metrics, None

    if blur_status == "FAIL":
        metrics.update({"status": "FAIL", "reason": f"Image too blurry (score {blur_score:.1f})"})
        return metrics, None

    if brightness_status != "Normal":
        metrics.update({"status": "FAIL", "reason": f"Image is {brightness_status}"})
        return metrics, None

    # Calculate quality score (0-100)
    q_blur = min(100, (blur_score / 300) * 100)
    q_size = min(100, (face_size_pct / 20) * 100)
    metrics["quality_score"] = int((q_blur * 0.5) + (q_size * 0.5))
    metrics["status"] = "PASS"
    metrics["reason"] = "Passed all checks"

    cropped_face = img[y1:y2, x1:x2]
    return metrics, cropped_face
