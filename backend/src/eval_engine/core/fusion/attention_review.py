"""Research-only attention over quality indicators. No default or seeded predictions."""
import numpy as np
from scipy.optimize import minimize
from scipy.special import softmax, expit


def predict(params, x):
    valid = np.isfinite(x)
    values = np.nan_to_num(x)
    logits = np.where(valid,params[:3]+params[3:6]*values,-1e9)
    attention = softmax(logits,axis=1)*valid
    return expit(params[6]+np.sum(attention*values*params[7:],axis=1))


def fit(x,y):
    def objective(params):
        prob = predict(params,x).clip(1e-9,1-1e-9)
        return -np.mean(y*np.log(prob)+(1-y)*np.log1p(-prob))+.001*np.sum(params**2)
    result = minimize(objective,np.zeros(10),method="L-BFGS-B")
    if not result.success:
        raise RuntimeError("Attention model did not converge")
    return result.x


def experiment(records):
    sets = {"train":[], "validation":[], "test":[]}
    subjects = {}
    for row in records:
        subject = row["subject"].strip()
        split = row["split"]
        if not subject or split not in sets or subjects.setdefault(subject,split)!=split:
            raise ValueError("Invalid split or subject leakage")
        if not row["license"].strip() or row["needs_review"] not in (0,1):
            raise ValueError("Missing data license or binary quality label")
        features = row["features"]
        if len(features)!=3 or all(v is None for v in features) or any(
                v is not None and not 0<=v<=1 for v in features):
            raise ValueError("Expected three bounded quality features with at least one observation")
        sets[split].append(row)
    arrays = {}
    for split,rows in sets.items():
        x = np.array([r["features"] for r in rows],float)
        y = np.array([r["needs_review"] for r in rows],float)
        if len(set(y))<2:
            raise ValueError("Both labels required in every split")
        arrays[split] = (x,y)
    def measure(p,y):
        return {"brier":round(float(np.mean((p-y)**2)),5),
                "accuracy":round(float(np.mean((p>=.5)==y)),5)}
    result = {"subjects":len(subjects),"windows":{k:len(v) for k,v in sets.items()}}
    for index,label in enumerate(["full","without_audio","without_camera","without_transcript"]):
        def mask(features):
            out = features.copy()
            if index:
                out[:,index-1] = np.nan
            return out
        x,y = arrays["train"]
        params = fit(mask(x),y)
        result[label] = {split:measure(predict(params,mask(a)),b) for split,(a,b) in arrays.items()
                         if split!="train"}
        if not index:
            result["parameters"] = params.tolist()
    return result
