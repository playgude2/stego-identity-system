"""
FaceNet face embedding extraction and matching.

Models:
  - MTCNN:             Face detection + alignment
  - InceptionResnetV1: FaceNet (vggface2 weights) for 512-dim embeddings

Output: 512-dimensional float16 vector (unit normalised).
  Same person: cosine similarity > 0.65
  Different:   cosine similarity < 0.40

First run downloads ~90MB model weights (cached after).
"""

import numpy as np
import torch
import cv2
from PIL import Image
from functools import lru_cache
from facenet_pytorch import MTCNN, InceptionResnetV1


@lru_cache(maxsize=1)
def _get_models() -> tuple:
    """Load FaceNet models once at startup. Cached singleton."""
    device = 'cuda' if torch.cuda.is_available() else 'cpu'

    mtcnn = MTCNN(
        image_size=160,
        margin=20,
        min_face_size=40,
        thresholds=[0.6, 0.7, 0.7],
        factor=0.709,
        keep_all=False,
        device=device,
        post_process=True,
    )

    facenet = InceptionResnetV1(
        pretrained='vggface2'
    ).eval().to(device)

    print(f"FaceNet loaded on {device}")
    return mtcnn, facenet, device


def check_face_quality(img: Image.Image) -> dict:
    """
    Run quality checks before attempting embedding.
    Returns dict with 'ok' bool and list of 'issues'.
    """
    issues = []
    img_np = np.array(img.convert('RGB'))
    gray = cv2.cvtColor(img_np, cv2.COLOR_RGB2GRAY)

    blur_score = float(cv2.Laplacian(gray, cv2.CV_64F).var())
    if blur_score < 15:
        issues.append(
            f"Image too blurry (score {blur_score:.0f}, need >15). "
            "Hold the camera steady and ensure good lighting."
        )

    w, h = img.size
    if w < 200 or h < 200:
        issues.append(f"Image too small ({w}x{h}px). Minimum 200x200px.")

    mtcnn, _, _ = _get_models()
    boxes, probs = mtcnn.detect(img.convert('RGB'))

    if boxes is None or len(boxes) == 0:
        issues.append(
            "No face detected. Ensure face is clearly visible, "
            "well-lit, and facing camera."
        )
    else:
        box = boxes[0]
        face_w = float(box[2] - box[0])
        face_h = float(box[3] - box[1])
        face_prob = float(probs[0])

        if face_w < 80 or face_h < 80:
            issues.append(
                f"Face too small in image ({face_w:.0f}x{face_h:.0f}px). "
                "Move closer to camera."
            )

        if face_prob < 0.95:
            issues.append(
                f"Face detection confidence low ({face_prob:.2f}). "
                "Ensure face is fully visible and well-lit."
            )

        if len(boxes) > 1:
            issues.append("Multiple faces detected. Use a photo with only one person.")

    return {
        "ok": len(issues) == 0,
        "issues": issues,
        "blur_score": round(blur_score, 1),
    }


def extract_embedding(img: Image.Image) -> list[float]:
    """
    Extract normalised 512-dimensional face embedding.

    Returns:
        List of 512 float16 values (unit normalised).

    Raises:
        ValueError: If no face is detected in the image.
    """
    mtcnn, facenet, device = _get_models()

    face_tensor = mtcnn(img.convert('RGB'))

    if face_tensor is None:
        raise ValueError(
            "No face detected. Ensure the face is clearly visible, "
            "well-lit, and at least 80x80 pixels in the image."
        )

    with torch.no_grad():
        embedding = facenet(face_tensor.unsqueeze(0).to(device))

    emb_np = embedding[0].cpu().numpy()

    norm = np.linalg.norm(emb_np)
    if norm > 0:
        emb_np = emb_np / norm

    return [float(np.float16(x)) for x in emb_np]


def cosine_similarity(emb1: list[float], emb2: list[float]) -> float:
    """Compute cosine similarity between two face embeddings."""
    a = np.array(emb1, dtype=np.float32)
    b = np.array(emb2, dtype=np.float32)

    a = a / (np.linalg.norm(a) + 1e-10)
    b = b / (np.linalg.norm(b) + 1e-10)

    return float(np.dot(a, b))


def match_faces(
    stored_embedding: list[float],
    live_img: Image.Image,
    threshold: float = 0.65,
) -> tuple[bool, float]:
    """
    Compare a stored face embedding against a live face photo.

    Returns:
        Tuple of (is_match: bool, similarity_score: float)
    """
    live_embedding = extract_embedding(live_img)
    score = cosine_similarity(stored_embedding, live_embedding)
    return score >= threshold, round(score, 4)
