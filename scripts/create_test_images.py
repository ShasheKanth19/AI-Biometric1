import cv2
import numpy as np
import os

def create_dummy_images():
    output_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "samples")
    if not os.path.exists(output_dir):
        os.makedirs(output_dir)

    # Image 1: A "face-like" structure (circle on canvas)
    # Note: Detector won't actually detect this as a face, so 'detect_face' returns None.
    # But it allows the script to run without file errors.
    img1 = np.zeros((300, 300, 3), dtype=np.uint8)
    cv2.circle(img1, (150, 150), 100, (255, 255, 255), -1) # White circle
    cv2.imwrite(os.path.join(output_dir, "sample1.jpg"), img1)

    # Image 2: Similar but slightly different
    img2 = np.zeros((300, 300, 3), dtype=np.uint8)
    cv2.circle(img2, (150, 150), 90, (200, 200, 255), -1) 
    cv2.imwrite(os.path.join(output_dir, "sample2.jpg"), img2)
    
    print(f"Created dummy samples in {output_dir}")

if __name__ == "__main__":
    create_dummy_images()
