"""Paired person-level statistics. Never resample individual answers or heads."""
import numpy as np
from dataset.validate import LABELS
from .aggregation import SEEDS


def paired(baseline, proposed):
    a,b = np.asarray(baseline,float),np.asarray(proposed,float)
    if a.shape!=b.shape or a.ndim!=2 or a.shape[1]!=2 or len(a)<2:
        raise ValueError('Expected paired clean and damaged participant losses')
    if not np.isfinite([a,b]).all() or np.min([a,b])<0:
        raise ValueError('Invalid loss')
    indices = np.random.default_rng(2026).integers(len(a),size=(10000,len(a)))
    x,y = a[indices].mean(axis=1),b[indices].mean(axis=1)
    delta = a[:,1]-b[:,1]
    low,high = np.quantile(x[:,1]-y[:,1],[.025,.975])
    # A zero denominator with increased error fails conservatively.
    ratio = np.divide(y[:,0]-x[:,0],x[:,0],out=np.zeros(len(x)),where=x[:,0]>0)
    ratio[(x[:,0]==0)&(y[:,0]>0)] = np.inf
    upper = float(np.quantile(ratio,.975,method='higher'))
    clean_ok = upper < .01 if a[:,0].mean()>0 else b[:,0].mean()==0
    return dict(participants=len(a),damaged_delta=float(delta.mean()),
                damaged_ci95=[float(low),float(high)],
                clean_relative_upper=upper if np.isfinite(upper) else None,
                clean_guardrail_pass=bool(clean_ok),positive_interval=bool(low>0),
                both_criteria=bool(clean_ok and low>0))


def evaluate(predictions, y, flags):
    if y.ndim!=2 or y.shape[1]!=5 or not np.isfinite(y).all():
        raise ValueError('Five participant ratings required')
    metrics, losses = {}, {}
    for key,pred in predictions.items():
        if pred.shape!=(len(y),len(SEEDS),7,5) or not np.isfinite(pred).all():
            raise ValueError('Missing seed, position or rating')
        diff = pred-y[:,None,None,:]
        metrics[key] = {}
        columns = []
        for name,part in [('clean',diff[:,:,:1]),('damaged',diff[:,:,1:])]:
            squared = part**2
            columns.append(squared.mean(axis=(1,2,3)))
            metrics[key][name] = dict(mse=float(squared.mean()),mae=float(abs(part).mean()),
                by_rating=dict(zip(LABELS,squared.mean(axis=(0,1,2)).tolist())),
                by_seed=dict(zip(map(str,SEEDS),squared.mean(axis=(0,2,3)).tolist())),
                by_position=squared.mean(axis=(0,1,3)).tolist())
        losses[key] = np.column_stack(columns)
    return dict(metrics=metrics,primary=paired(losses['equal'],losses['combined']),
                fallback_participant_conditions=int(flags[:,0].sum()),
                total_participant_conditions=len(y)*7)
