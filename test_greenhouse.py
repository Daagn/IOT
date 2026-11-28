"""Secondary test on distant canopy photographs from the independent spring greenhouse."""
import argparse
import csv
import hashlib
import inspect
import json
from collections import Counter
from pathlib import Path

import numpy as np
from predict import Encoder, score_features


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("canopy", type=Path)
    parser.add_argument("model", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--cache", required=True, type=Path)
    parser.add_argument("--prepare-only", action="store_true")
    args = parser.parse_args()
    signature = hashlib.sha256(inspect.getsource(Encoder).encode() + (args.model / "encoder.onnx").read_bytes()).hexdigest()
    with (args.canopy / "metadata.csv").open(encoding="utf-8-sig", newline="") as stream:
        rows = [r for r in csv.DictReader(stream) if r["greenhouse"] == "spring_greenhouse"]
    names = [r["file"] for r in rows]
    assert len(set(names)) == len(names) == 120
    if args.cache.exists():
        with np.load(args.cache, allow_pickle=False) as cache:
            assert cache["signature"].item() == signature and cache["names"].tolist() == names
            features = cache["features"]
    else:
        encoder = Encoder(args.model, threads=2)
        features = np.stack([encoder(args.canopy / name) for name in names])
        np.savez_compressed(args.cache, signature=signature, names=names, features=features)
    if args.prepare_only:
        print("Prepared independent image features", len(rows)); return
    with np.load(args.model / "classifier.npz", allow_pickle=False) as head:
        scores, similarities = score_features(features, head)
        winners = np.argmax(scores, axis=1)
        predictions = head["classes"][winners]
        peaks = scores[np.arange(len(winners)), winners]
        accept = (similarities >= head["similarity_floor"]) & (peaks >= head["min_score"])
    stats = Counter()
    items = []
    for row, predicted, peak, is_accepted in zip(rows, predictions, peaks, accept):
        coarse = "seedling" if predicted in ("seedling","vegetative") else str(predicted)
        label = row["stage"]
        correct = coarse == label
        stats[(label, "correct")] += int(correct)
        stats[(label, "count")] += 1
        items.append(dict(file=row["file"], population_stage=label, predicted=str(predicted),
                          predicted_three_groups=coarse, correct=correct, score=float(peak),
                          review=not bool(is_accepted)))
    args.output.mkdir(parents=True, exist_ok=True)
    with (args.output/"greenhouse_predictions.csv").open("w", newline="",encoding="utf-8-sig") as f:
        wr=csv.DictWriter(f, fieldnames=list(items[0])); wr.writeheader(); wr.writerows(items)
    report = dict(dataset="https://github.com/Dalaoyuan2020/greenhouse-tomato-canopy-dataset",
                  revision="1a2930bd0a1a7e6e84a4c76bab979def1c2e8e89",split="spring_greenhouse",
                  tested_on="120 archived 720px previews. Reference labels describe a dated crop population. Predictions seedling and vegetative are mapped to the reference seedling class.", images=len(items),
                  correct=sum(r["correct"] for r in items), accepted=int(accept.sum()),
                  accepted_correct=sum(r["correct"] and not r["review"] for r in items),
                  stages={s:dict(count=stats[s,"count"],correct=stats[s,"correct"]) for s in ("seedling","flowering","fruiting")})
    (args.output/"greenhouse_evaluation.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    print(report)


if __name__ == "__main__":
    main()
