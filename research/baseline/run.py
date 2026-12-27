"""Validation-only training. Keep blind test answers out of model selection."""
import argparse
import json
from pathlib import Path
import numpy as np
from dataset.validate import read,load_split,LABELS
from .model import Baseline


def original_scale(normalized):
    return 1+4*normalized


def folds(size,k,seed):
    if not 2 <= k <= size:
        raise ValueError('Invalid fold count')
    groups = np.array_split(np.random.default_rng(seed).permutation(size),k)
    for i,held in enumerate(groups):
        yield np.concatenate(groups[:i]+groups[i+1:]), held


def subset(data,index):
    ids,xs,y = data
    return [ids[i] for i in index],[x[index] for x in xs],y[index]


def metrics(heads, target):
    if heads.shape!=(len(target),6,32,5) or target.shape!=(len(heads),5):
        raise ValueError("Misaligned predictions")
    diff = heads.astype(float).mean(axis=(1,2))-target
    if not np.isfinite(diff).all():
        raise ValueError("Invalid prediction or rating")
    return dict(mse=float(np.mean(diff**2)),mae=float(np.mean(abs(diff))),
                per_dimension=dict(zip(LABELS,(diff**2).mean(axis=0).tolist())))


def train(model,training,validation,out,epochs,seed):
    ids,features,ratings = training
    valid_ids,vx,vy = validation
    if epochs<1 or ratings is None or vy is None or set(ids)&set(valid_ids):
        raise ValueError("Training and validation must be labelled and disjoint")
    out.mkdir(parents=True,exist_ok=False)
    rng = np.random.default_rng(seed)
    best = float("inf")
    history = []
    for epoch in range(epochs):
        order = rng.permutation(len(ids))
        for offset in range(0,len(ids),64):
            batch = order[offset:offset+64]
            model.update([x[batch] for x in features],(ratings[batch]-1)/4)
        predictions = original_scale(model.forward(vx)[0])
        record = dict(epoch=epoch+1,seed=seed,**metrics(predictions,vy))
        history.append(record)
        if record["mse"]<best:
            best = record["mse"]
            np.savez(out/"best.npz",**model.params)
            np.savez(out/"validation.npz",ids=np.array(valid_ids),heads=predictions)
        (out/"history.json").write_text(json.dumps(history,indent=2))
    return history


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root",type=Path)
    parser.add_argument("--epochs",type=int,default=200)
    parser.add_argument("--seed",type=int,default=42)
    parser.add_argument("--folds",type=int,default=0,help="Cross-validate only on training participants")
    args = parser.parse_args()
    people = read(args.root)
    seen = set()
    training = load_split(people,"train",seen=seen)
    out = args.root/"runs"/f"seed-{args.seed}"
    if args.folds:
        for i,(fit,held) in enumerate(folds(len(training[0]),args.folds,args.seed)):
            history = train(Baseline(seed=args.seed),subset(training,fit),subset(training,held),
                            out.parent/f"cv-{args.folds}-seed-{args.seed}"/f"fold-{i}",args.epochs,args.seed)
            print("Fold",i,"final epoch",history[-1])
    else:
        validation = load_split(people,"validation",seen=seen)
        history = train(Baseline(seed=args.seed),training,validation,out,args.epochs,args.seed)
        print("Best validation",min(history,key=lambda r:r["mse"]))
