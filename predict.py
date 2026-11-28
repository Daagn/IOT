"""Nhận diện bốn dấu hiệu sinh trưởng của cà chua từ ảnh RGB trên CPU."""

import argparse
import json
from pathlib import Path

import numpy as np
import onnxruntime as ort
from PIL import Image, ImageOps

from nutrition import STAGES, get_nutrition


PACKAGE = Path(__file__).resolve().parent
NAMES = {stage: info[0] for stage, info in STAGES.items()}
SIDE = 280
MEAN = np.array([0.485, 0.456, 0.406], dtype=np.float32)
STD = np.array([0.229, 0.224, 0.225], dtype=np.float32)


def unit_vector(x):
    return x / max(1e-8, float(np.linalg.norm(x)))


class Encoder:
    def __init__(self, model_dir=PACKAGE, threads=4):
        options = ort.SessionOptions()
        options.intra_op_num_threads = threads
        options.inter_op_num_threads = 1
        self.session = ort.InferenceSession(
            str(Path(model_dir) / "encoder.onnx"), sess_options=options,
            providers=["CPUExecutionProvider"],
        )

    def __call__(self, path, mirror=False):
        with Image.open(path) as source:
            photo = ImageOps.exif_transpose(source).convert("RGB")
        if mirror:
            photo = ImageOps.mirror(photo)
        fitted = ImageOps.contain(photo, (SIDE, SIDE), method=Image.Resampling.BICUBIC)
        offset = ((SIDE - fitted.width) // 2, (SIDE - fitted.height) // 2)
        canvas = Image.new("RGB", (SIDE, SIDE), (124, 116, 104))
        canvas.paste(fitted, offset)
        x = (np.asarray(canvas, dtype=np.float32) / 255.0 - MEAN) / STD
        x = np.ascontiguousarray(x.transpose(2, 0, 1)[None])
        tokens = self.session.run(["last_hidden_state"], {"pixel_values": x})[0][0]
        # Pool only patches whose centres fall on the photograph.
        grid = tokens[1:].reshape(SIDE // 14, SIDE // 14, -1)
        centres = np.arange(SIDE // 14) * 14 + 7
        x_ok = (centres >= offset[0]) & (centres < offset[0] + fitted.width)
        y_ok = (centres >= offset[1]) & (centres < offset[1] + fitted.height)
        region = grid[y_ok][:, x_ok]
        if region.size == 0:
            raise ValueError("Ảnh quá dài hoặc quá hẹp. Bạn có thể chọn ảnh khác.")
        return unit_vector(np.concatenate([unit_vector(tokens[0]), unit_vector(region.mean((0, 1)))]))


def basis(features, reference, gamma):
    if gamma == 0:
        return features * 10.0
    cosine = np.clip(features @ reference.T, -1.0, 1.0)
    return np.exp(-gamma * (1 - cosine))


def softmax(logits):
    e = np.exp(logits - np.max(logits, axis=-1, keepdims=True))
    return e / e.sum(axis=-1, keepdims=True)


def score_features(features, head):
    features = np.atleast_2d(features)
    similarities = np.max(features @ head["reference"].T, axis=1)
    rep = basis(features, head["reference"], float(head["gamma"]))
    logits = rep @ head["coef"].T + head["intercept"]
    scores = softmax(logits / float(head["temperature"]))
    return scores, similarities


class Predictor:
    def __init__(self, model_dir=PACKAGE):
        self.encoder = Encoder(model_dir)
        with np.load(Path(model_dir) / "classifier.npz", allow_pickle=False) as archive:
            self.head = dict(archive)

    def predict(self, path, system=None):
        head = self.head
        all_scores, similarities = score_features(self.encoder(path), head)
        scores, sim = all_scores[0], float(similarities[0])
        top = int(np.argmax(scores))
        stage = str(head["classes"][top])
        score = float(scores[top])
        reason = ""
        if sim < float(head["similarity_floor"]):
            reason = "Ảnh ít giống ảnh đã dùng để huấn luyện. Hãy xác nhận tại vườn."
        elif score < float(head["min_score"]):
            reason = "Điểm cho giai đoạn dự đoán chưa đạt ngưỡng đưa ra gợi ý."
        return {
            "stage": stage, "stage_vi": NAMES[stage], "score": score,
            "review": bool(reason), "reason": reason,
            "scores": dict(zip(map(str, head["classes"]), map(float, scores))),
            "nutrition": get_nutrition(None if reason else stage, system),
        }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", type=Path)
    parser.add_argument("--system", choices=("soil", "hydroponic"))
    args = parser.parse_args()
    print(json.dumps(Predictor().predict(args.image, args.system), indent=2, ensure_ascii=False))
