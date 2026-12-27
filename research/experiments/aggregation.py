"""Research only. All ratings use original 1-5 units."""
import numpy as np

SEEDS = (11, 23, 37, 53, 71)
GRID = (0., .1, 1., 10.)
ALPHA = .30


def pcm_pair(samples, gain_db=12):
    x = np.asarray(samples)
    if x.dtype.kind != 'f' or x.ndim != 1 or not len(x) or not np.isfinite(x).all() or abs(x).max() > 1:
        raise ValueError('Expected finite, normalized mono PCM')
    if gain_db not in (6, 12, 18):
        raise ValueError('Unregistered gain')
    damaged = np.clip(x.astype(np.float64)*10**(gain_db/20), -1, 1).astype(np.float32)
    return damaged, np.array([np.mean(np.abs(a)<.99) for a in (x,damaged)])


def training_scale(y):
    if y.ndim != 2 or y.shape[1] != 5 or len(y)<2 or not np.isfinite(y).all():
        raise ValueError('Expected training ratings')
    return np.maximum(y.astype(float).var(axis=0),1e-6)


def weights(q, u, penalty):
    q, u = np.asarray(q,float), np.asarray(u,float)
    if (q.shape != u.shape or q.shape[-1:] != (6,) or penalty not in GRID
            or not np.isfinite(q).all() or not np.isfinite(u).all()
            or (q<0).any() or (q>1).any() or (u<0).any()):
        raise ValueError('Invalid quality, disagreement or penalty')
    scores = (.01+q)/(1+penalty*u)
    flags = q.max(axis=-1)==0
    w = (1-ALPHA)/6 + ALPHA*scores/scores.sum(axis=-1,keepdims=True)
    return np.where(flags[...,None],1/6,w), flags


def summarize(heads,scale):
    # subject x seed x question x head x rating
    if (heads.ndim!=5 or heads.shape[1:]!=(len(SEEDS),6,32,5)
            or not np.isfinite(heads).all() or scale.shape!=(5,)
            or not np.isfinite(scale).all() or np.any(scale<=0)):
        raise ValueError('Invalid prediction tensor or training variance')
    heads = heads.astype(float)
    return heads.mean(axis=-2), (heads.var(axis=-2)/scale).mean(axis=-1)


def conditions(clean, damaged, quality, scale):
    a,u = summarize(clean,scale)
    b,v = summarize(damaged,scale)
    if clean.shape!=damaged.shape or quality.shape!=(len(a),6,2):
        raise ValueError('Unpaired features')
    # Position zero is clean. Positions 1-6 replace just one answer each.
    replace = np.vstack([np.zeros((1,6),bool),np.eye(6,dtype=bool)])[None,None]
    prediction = np.where(replace[...,None],b[:,:,None],a[:,:,None])
    disagreement = np.where(replace,v[:,:,None],u[:,:,None])
    q = np.where(replace,quality[:,None,None,:,1],quality[:,None,None,:,0])
    return prediction, np.broadcast_to(q,disagreement.shape), disagreement


def reduce_answers(p,w):
    return np.einsum('...qd,...q->...d',p,w)


def select(validation, y):
    p,q,u = validation
    if y.shape!=(len(p),5) or not np.isfinite(y).all():
        raise ValueError('Invalid validation labels')
    costs = {}
    for penalty in GRID:
        predicted = reduce_answers(p,weights(q,u,penalty)[0])
        costs[penalty] = float(np.mean((predicted[:,:,1:]-y[:,None,None,:])**2))
    disagreement_costs = {}
    for penalty in GRID:
        predicted = reduce_answers(p,weights(np.ones_like(q),u,penalty)[0])
        disagreement_costs[penalty] = float(np.mean((predicted[:,:,1:]-y[:,None,None,:])**2))
    # Constant question weights fitted to validation errors only.
    error = ((p[:,:,0]-y[:,None,None,:])**2).mean(axis=(0,1,3))
    fixed = weights(1/(1+error),np.zeros(6),0)[0]
    return dict(penalty=min(GRID,key=costs.get),validation_mse=costs,
                disagreement_penalty=min(GRID,key=disagreement_costs.get),
                disagreement_validation_mse=disagreement_costs,fixed=fixed.tolist())


def variants(data, config):
    p,q,u = data
    penalty = config['penalty']
    combined, flags = weights(q,u,penalty)
    rng = np.random.default_rng(2026)
    order = rng.random((len(p),1,1,6)).argsort(axis=-1)
    methods = dict(equal=np.full_like(q,1/6),quality_only=weights(q,u,0)[0],
                   disagreement_only=weights(np.ones_like(q),u,config['disagreement_penalty'])[0],
                   combined=combined,permuted=np.take_along_axis(combined,order,axis=-1),
                   fixed_question=np.broadcast_to(config['fixed'],q.shape))
    return {k:reduce_answers(p,np.where(flags[...,None],1/6,w))
            for k,w in methods.items()},flags
