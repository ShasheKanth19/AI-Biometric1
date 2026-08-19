import argparse
import os
import cv2
import numpy as np
from utils import load_onnx, load_dnn_detector, detect_face, preprocess_face, get_embedding, compute_similarity

def main():
    parser = argparse.ArgumentParser(description="Phase 1 Demo: Face Verification CLI")
    parser.add_argument("--img1", type=str, required=True, help="Path to first image")
    parser.add_argument("--img2", type=str, required=True, help="Path to second image")
    parser.add_argument("--output", type=str, default="../outputs", help="Directory to save crop outputs")
    
    args = parser.parse_args()

    # Paths
    script_dir = os.path.dirname(os.path.abspath(__file__))
    project_root = os.path.dirname(script_dir)
    models_dir = os.path.join(project_root, "models")
    
    onnx_path = os.path.join(models_dir, "arcface_fixed.onnx")
    proto_path = os.path.join(models_dir, "deploy.prototxt")
    caffemodel_path = os.path.join(models_dir, "res10_300x300_ssd_iter_140000.caffemodel")
    
    # 1. Load Models
    print("Loading models...")
    try:
        sess, input_name = load_onnx(onnx_path)
        detector = load_dnn_detector(proto_path, caffemodel_path)
    except Exception as e:
        print(f"Error loading models: {e}")
        return

    # 2. Process Images
    img_paths = [args.img1, args.img2]
    embeddings = []
    
    if not os.path.exists(args.output):
        os.makedirs(args.output)
        
    print("-" * 30)
    for i, path in enumerate(img_paths):
        print(f"Processing Image {i+1}: {path}")
        
        if not os.path.exists(path):
            print(f"Error: File not found: {path}")
            return
            
        img = cv2.imread(path)
        if img is None:
            print("Error: Could not read image.")
            return
            
        # Detect
        face = detect_face(img, detector)
        if face is None:
            print("No face detected!")
            return
        
        # Save Crop
        crop_filename = f"crop_img{i+1}.jpg"
        crop_path = os.path.join(args.output, crop_filename)
        cv2.imwrite(crop_path, face)
        print(f"  Face detected. Crop saved to {crop_path}")
        
        # Preprocess
        tensor = preprocess_face(face)
        
        # Embed
        emb = get_embedding(sess, input_name, tensor)
        embeddings.append(emb)
        
        print(f"  Embedding generated (First 5 dim): {emb[:5]}")
        
    # 3. Compare
    print("-" * 30)
    score = compute_similarity(embeddings[0], embeddings[1])
    print(f"Cosine Similarity Score: {score:.4f}")
    
    threshold = 0.5 # Default threshold
    if score >= threshold:
        print("Verdict: MATCH (Same Person)")
    else:
        print("Verdict: NO MATCH (Different Persons)")
    print("-" * 30)

if __name__ == "__main__":
    main()
