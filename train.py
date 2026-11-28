"""Fit and evaluate a four-class tomato stage classifier from a grouped CSV."""

import argparse
import csv
import hashlib
import inspect
import json
import os
import tempfile
from collections import Counter
from pathlib import Path

import numpy as np
from scipy.optimize import minimize_scalar
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report, confusion_matrix, f1_score, log_loss
from threadpoolctl import threadpool_limits

from predict import Encoder, NAMES, PACKAGE, basis, score_features, softmax, unit_vector


class FeatureCache:
    def __init__(self, cache_dir):
        version = hashlib.sha256((PACKAGE / "encoder.onnx").read_bytes())
        version.update(inspect.getsource(Encoder).encode())
        version.update(inspect.getsource(unit_vector).encode())
        version.update(b"dinov2small-280-imagenet-rgb-cls-mean-valid-v1")
        self.directory = Path(cache_dir) / version.hexdigest()[:16]
        self.directory.mkdir(parents=True, exist_ok=True)
        self.encoder = Encoder()

    def get(self, path, digest, mirror=False):
        target = self.directory / (digest + ("-mirror" if mirror else "") + ".npy")
        if target.exists():
            return np.load(target, allow_pickle=False)
        feature = self.encoder(path, mirror=mirror)
        with tempfile.NamedTemporaryFile(dir=self.directory, delete=False, suffix=".tmp") as f:
            np.save(f, feature)
        os.replace(f.name, target)
        return feature


def load_manifest(path):
    root = path.parent.resolve()
    with path.open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    if not rows:
        raise ValueError("Empty dataset manifest")
    required = {"file", "stage", "group_id", "split", "sha256"}
    if not required.issubset(rows[0]):
        raise ValueError(f"Missing columns: {required.difference(rows[0])}")
    groups = {}
    hashes = set()
    for row in rows:
        filename = (root / row["file"]).resolve()
        if not filename.is_relative_to(root) or row["stage"] not in NAMES:
            raise ValueError(f"Invalid filename or stage: {row['file']}")
        if row["split"] not in ("train", "val", "test"):
            raise ValueError(f"Unknown partition: {row['split']}")
        group = row["group_id"].strip()
        if not group or groups.setdefault(group, row["split"]) != row["split"]:
            raise ValueError(f"Group belongs to more than one partition: {group}")
        digest = hashlib.sha256(filename.read_bytes()).hexdigest()
        if digest != row["sha256"] or digest in hashes:
            raise ValueError(f"Incorrect hash or repeated image: {row['file']}")
        hashes.add(digest)
    for split in ("train", "val", "test"):
        if {r["stage"] for r in rows if r["split"] == split} != set(NAMES):
            raise ValueError(f"Expected each of the four stages in {split}")
    return rows


def weights_for_groups(labels, groups):
    weights = np.empty(len(labels), dtype=np.float64)
    for label in np.unique(labels):
        mask = labels == label
        counts = Counter(groups[mask])
        w = np.array([1 / np.sqrt(counts[g]) for g in groups[mask]])
        weights[mask] = (w / w.sum()) * (len(labels) / len(NAMES))
    return weights


def fit_head(train_x, mirror_x, labels, groups, val_x, val_y):
    reference = np.vstack((train_x, mirror_x))
    train_labels = np.tile(labels, 2)
    weights = np.tile(weights_for_groups(labels, groups), 2) * 0.5
    best = None
    trials = []
    for gamma in (0.0, 4.0):
        tr, va = basis(reference, reference, gamma), basis(val_x, reference, gamma)
        for c in (0.1, 1.0, 10.0):
            model = LogisticRegression(C=c, max_iter=1500, tol=1e-6)
            model.fit(tr, train_labels, sample_weight=weights)
            logits = model.decision_function(va)
            predictions = model.classes_[logits.argmax(1)]
            macro_f1 = float(f1_score(val_y, predictions, labels=list(NAMES), average="macro"))
            loss = float(log_loss(val_y, softmax(logits), labels=model.classes_))
            params = dict(kernel_gamma=gamma, C=c, validation_macro_f1=macro_f1,
                          validation_log_loss=loss)
            trials.append(params)
            rank = (macro_f1, -loss)
            if best is None or rank > best[0]:
                best = (rank, model, logits, params)
    _, model, logits, params = best
    temperature = float(minimize_scalar(
        lambda t: log_loss(val_y, softmax(logits / t), labels=model.classes_),
        bounds=(0.65, 3), method="bounded",
    ).x)
    floor = float(np.quantile((val_x @ reference.T).max(1), 0.025))
    # This fixed score rule and validation-based similarity threshold can defer advice.
    head = dict(reference=reference, classes=model.classes_, gamma=params["kernel_gamma"],
                coef=model.coef_, intercept=model.intercept_, temperature=temperature,
                similarity_floor=floor, min_score=0.65)
    return head, dict(best=params, trials=trials, temperature=temperature,
                      similarity_floor=floor, min_score=head["min_score"])


def evaluate(rows, embeddings, head, baseline, csv_path):
    classes = list(NAMES)
    truth = np.array([r["stage"] for r in rows])
    probs, similarities = score_features(embeddings, head)
    idx = probs.argmax(1)
    predicted = head["classes"][idx]
    peak = probs.max(1)
    matching = predicted == truth
    accepted = (peak >= head["min_score"]) & (similarities >= head["similarity_floor"])
    if csv_path is not None:
        with csv_path.open("w", encoding="utf-8-sig", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(["file", "group_id", "actual", "prediction", "score",
                             "nearest_similarity", "needs_review"])
            for i, row in enumerate(rows):
                writer.writerow([row["file"], row["group_id"], truth[i], predicted[i],
                                 f"{peak[i]:.7f}", f"{similarities[i]:.6f}", not accepted[i]])
    report = classification_report(truth, predicted, labels=classes, output_dict=True, zero_division=0)
    groups = np.array([r["group_id"] for r in rows])
    sources = np.array([r.get("provider") or r.get("source") or "unknown" for r in rows])
    by_source = {}
    for source in np.unique(sources):
        mask = sources == source
        by_source[str(source)] = dict(images=int(mask.sum()), correct=int(matching[mask].sum()),
                                      class_counts=dict(Counter(map(str,truth[mask]))))
    return dict(images=len(rows), groups=len({r["group_id"] for r in rows}), correct=int(matching.sum()),
                accuracy=float(matching.mean()), macro_f1=float(report["macro avg"]["f1-score"]),
                train_majority_baseline=float((truth == baseline).mean()),
                mean_group_accuracy=float(np.mean([matching[groups == g].mean() for g in np.unique(groups)])),
                class_counts=dict(Counter(str(stage) for stage in truth)), class_order=classes,
                confusion=confusion_matrix(truth, predicted, labels=classes).tolist(),
                by_class={k:report[k] for k in classes}, by_source=by_source, with_suggestion=int(accepted.sum()),
                correct_with_suggestion=int((matching & accepted).sum()), needs_review=int((~accepted).sum()))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, default=PACKAGE / "dataset" / "manifest.csv")
    parser.add_argument("--out", type=Path, default=PACKAGE)
    parser.add_argument("--cache", type=Path, default=PACKAGE / ".feature-cache")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    rows = load_manifest(args.manifest)
    partitions = {s:[r for r in rows if r["split"]==s] for s in ("train", "val", "test")}
    cache = FeatureCache(args.cache)

    def extract(items, mirror=False):
        features = []
        for i, r in enumerate(items, 1):
            features.append(cache.get(args.manifest.parent/r["file"], r["sha256"], mirror=mirror))
            if i % 25 == 0 or i == len(items):
                print(f"{r['split']} mirror={mirror} {i}/{len(items)}", flush=True)
        return np.stack(features)

    train, val = partitions["train"], partitions["val"]
    y = np.array([r["stage"] for r in train])
    val_y = np.array([r["stage"] for r in val])
    train_x, mirror_x, val_x = extract(train), extract(train, mirror=True), extract(val)
    with threadpool_limits(limits=2):
        head, selection = fit_head(train_x, mirror_x, y, np.array([r["group_id"] for r in train]),
                                   val_x, val_y)
    # Save before looking at test predictions. Test images never enter tuning or calibration.
    np.savez_compressed(args.out/"classifier.npz", **head)
    with np.load(args.out/"classifier.npz", allow_pickle=False) as f:
        deployed_head = dict(f)
    majority = Counter(y).most_common(1)[0][0]
    report = dict(model="Frozen DINOv2-small INT8; CLS and valid-patch mean; L2 logistic regression",
                  encoder_source="https://huggingface.co/onnx-community/dinov2-small/resolve/8b1f705a3a7f6f062f6bdd21986c1583d3ef105d/onnx/model_int8.onnx",
                  encoder_sha256=hashlib.sha256((PACKAGE/"encoder.onnx").read_bytes()).hexdigest(),
                  dataset_manifest_sha256=hashlib.sha256(args.manifest.read_bytes()).hexdigest(),
                  classifier_sha256=hashlib.sha256((args.out/"classifier.npz").read_bytes()).hexdigest(),
                  labels=NAMES, selection=selection, splits={})
    for split, x in (("train", train_x),("val", val_x),("test", extract(partitions["test"]))):
        csv_path = args.out/(split+"_predictions.csv") if split in ("val","test") else None
        report["splits"][split] = evaluate(partitions[split], x, deployed_head, majority, csv_path)
    (args.out/"evaluation.json").write_text(json.dumps(report, ensure_ascii=False, indent=2),encoding="utf-8")
    print(json.dumps(report["splits"]["test"], ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
