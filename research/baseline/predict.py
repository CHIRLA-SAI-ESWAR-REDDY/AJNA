"""Export predictions for authorized blind scoring. No test metrics or training."""
import argparse
import csv
from pathlib import Path
import numpy as np
from dataset.validate import read,load_split,LABELS
from .model import Baseline
from .run import original_scale


def export(model,xs,ids,folder):
    if len(ids)!=len(xs[0]) or len(set(ids))!=len(ids):
        raise ValueError("Misaligned participants")
    heads = original_scale(model.forward(xs)[0])
    if not np.isfinite(heads).all():
        raise ValueError("Invalid model output")
    folder.mkdir(parents=True,exist_ok=False)
    np.savez(folder/'answers.npz',ids=np.asarray(ids),heads=heads)
    with (folder/'ratings.csv').open('w',newline='') as out:
        writer = csv.writer(out)
        writer.writerow(['participant',*LABELS])
        writer.writerows([pid,*row] for pid,row in zip(ids,heads.mean(axis=(1,2))))


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('root',type=Path)
    parser.add_argument('checkpoint',type=Path)
    args = parser.parse_args()
    people = read(args.root)
    model = Baseline()
    with np.load(args.checkpoint,allow_pickle=False) as saved:
        if set(saved.files)!=set(model.params):
            raise ValueError('Checkpoint keys differ')
        for key,param in model.params.items():
            values = saved[key]
            if values.shape!=param.shape or not np.isfinite(values).all():
                raise ValueError('Invalid checkpoint')
            param[:] = values
    ids,xs,_ = load_split(people,'test')
    export(model,xs,ids,args.checkpoint.parent/'blind')
