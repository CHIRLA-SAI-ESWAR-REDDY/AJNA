"""Run from research/. Prepare audio, re-encode externally, lock validation, then evaluate."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import numpy as np

from baseline.model import Baseline
from baseline.run import original_scale
from dataset.validate import read, load_split, LABELS
from .aggregation import SEEDS, pcm_pair, training_scale, conditions, select, variants, summarize
from .statistics import evaluate


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as source:
        for block in iter(lambda:source.read(1048576),b''):
            h.update(block)
    return h.hexdigest()


def save(path,obj):
    encoded = json.dumps(obj,indent=2,allow_nan=False)
    with path.open('x',encoding='utf8') as out:
        out.write(encoded+'\n')


def prepare(root,people,gain):
    folder = root/f'gain-{gain}'
    folder.mkdir(exist_ok=False)
    manifest = {}
    for _,split,_,files in people.values():
        if split=='train':
            continue
        for path,key in files.values():
            source = path.with_suffix('.pcm.npy')
            pcm = np.load(source,allow_pickle=False)
            damaged,q = pcm_pair(pcm,gain)
            target = folder/(key+'.pcm.npy')
            np.save(target,damaged,allow_pickle=False)
            manifest[key] = dict(original=digest(source),damaged=digest(target),quality=q.tolist())
    save(folder/'pairs.json',manifest)


def load_damage(root,people,ids,xs,gain):
    folder = root/f'gain-{gain}'
    pairs = json.loads((folder/'pairs.json').read_text())
    audio = np.empty_like(xs[1])
    quality = np.empty((len(ids),6,2))
    for i,name in enumerate(ids):
        for q,(path,key) in people[name.casefold()][3].items():
            source = path.with_suffix('.pcm.npy')
            target = folder/(key+'.pcm.npy')
            meta = pairs[key]
            if digest(source)!=meta['original'] or digest(target)!=meta['damaged']:
                raise ValueError('Changed PCM')
            calculated,measures = pcm_pair(np.load(source,allow_pickle=False),gain)
            if not np.array_equal(np.load(target,allow_pickle=False),calculated):
                raise ValueError('Incorrect gain intervention')
            with np.load(folder/(key+'.encoded.npz'),allow_pickle=False) as item:
                if str(item['pcm_sha256'].item())!=meta['damaged']:
                    raise ValueError('Audio embedding does not match intervention')
                x = item['audio']
                if x.ndim!=2 or x.shape[1]!=audio.shape[2] or x.dtype.kind!='f' or not np.isfinite(x).all():
                    raise ValueError('Invalid audio features')
                audio[i,q-1] = x.max(axis=0)
            quality[i,q-1] = measures
    return audio,quality


def predict_pair(model,features,audio,quality):
    video,original,text = features
    def predict(x):
        return original_scale(model.forward([video,x,text])[0])
    clean,damaged = predict(original),predict(audio)
    # Embedding attenuation is an exploratory channel-only control.
    corrected = predict(audio*quality[:,:,1,None].astype('f'))
    return clean,damaged,corrected


def assemble(clean,damaged,corrected,quality,scale):
    data = conditions(clean,damaged,quality,scale)
    control = conditions(clean,corrected,quality,scale)[0].mean(axis=-2)
    return data,control


def score(data,control,config,labels):
    outputs,flags = variants(data,config)
    outputs['audio_only_correction'] = np.where(flags[...,None],outputs['equal'],control)
    if labels is None:
        return outputs,None
    return outputs,evaluate(outputs,labels,flags)


def test_ratings(path,ids):
    if not path.is_file():
        return None
    ratings = {}
    with path.open(encoding="utf-8-sig",newline="") as source:
        rows = csv.DictReader(source)
        if rows.fieldnames != ["participant",*LABELS]:
            raise ValueError("Unexpected test label columns")
        for row in rows:
            pid = row["participant"]
            if pid in ratings or None in row:
                raise ValueError("Duplicate or malformed test rating")
            ratings[pid] = [float(row[k]) for k in LABELS]
    if set(ids)!=set(ratings):
        raise ValueError("Test IDs disagree")
    values = np.asarray([ratings[i] for i in ids])
    if not np.isfinite(values).all() or values.min()<1 or values.max()>5:
        raise ValueError("Test ratings outside [1,5]")
    return values


def run(root,stage,gain):
    people = read(root)
    if any(split=="test" and y is not None for _,split,y,_ in people.values()):
        raise ValueError("Keep test ratings in a separate heldout.csv file")
    if stage=='prepare':
        return prepare(root,people,gain)
    if stage=='lock' and gain!=12:
        raise ValueError('Select on the primary 12 dB condition only')
    folder = root/f'gain-{gain}'
    lock = root/'gain-12'/'validation-lock.json'
    checkpoints = [root/'runs'/f'seed-{s}'/'best.npz' for s in SEEDS]
    signature = dict(manifest=digest(root/'manifest.csv'),seeds=list(SEEDS),
                     checkpoints=[digest(p) for p in checkpoints])
    if gain==12:
        signature['pairs'] = digest(folder/'pairs.json')
    if stage=='evaluate':
        config = json.loads(lock.read_text())
        if config['inputs']!=signature:
            raise ValueError('Manifest or checkpoint changed since validation')
    seen = set()
    labels = load_split(people,'train',seen=seen)[2]
    scale = training_scale(labels)
    val = load_split(people,'validation',seen=seen)
    ids,xs,y = val if stage=='lock' else load_split(people,'test',seen=seen)
    audio,quality = load_damage(root,people,ids,xs,gain)
    runs = []
    model = Baseline()
    for path in checkpoints:
        with np.load(path,allow_pickle=False) as weights:
            if set(weights.files)!=set(model.params):
                raise ValueError('Unexpected checkpoint layout')
            for k,w in model.params.items():
                values = weights[k]
                if w.shape!=values.shape or not np.isfinite(values).all():
                    raise ValueError('Bad checkpoint')
                w[:] = values
        runs.append(predict_pair(model,xs,audio,quality))
    clean,damaged,attenuated = (np.stack(x,axis=1) for x in zip(*runs))
    data,control = assemble(clean,damaged,attenuated,quality,scale)
    if stage=='lock':
        config = select(data,y)
        config.update(inputs=signature,training_variance=scale.tolist())
        save(lock,config)
        print('Validation locked. Selected penalty',config['penalty'])
        return
    y = test_ratings(root/"heldout.csv",ids)
    outputs,report = score(data,control,config,y)
    all_p,all_u = summarize(damaged,scale)
    all_q = np.broadcast_to(quality[:,None,:,1],all_u.shape)
    uniform,uniform_flags = variants((all_p[:,:,None],all_q[:,:,None],all_u[:,:,None]),config)
    uniform_control = summarize(attenuated,scale)[0].mean(axis=2)[:,:,None,:]
    uniform['audio_only_correction'] = np.where(uniform_flags[...,None],uniform['equal'],uniform_control)
    if report is not None:
        report['all_six_damaged_mse'] = {
            name:float(np.mean((p-y[:,None,None,:])**2)) for name,p in uniform.items()}
        report['all_six_fallbacks'] = int(uniform_flags[:,0].sum())
        # Person-level diagnostic, not a head-level significance test.
        disagreement = data[2][:,:,1:].mean(axis=(1,2,3))
        error = ((outputs['equal'][:,:,1:]-y[:,None,None,:])**2).mean(axis=(1,2,3))
        report['disagreement_error_pearson'] = (float(np.corrcoef(disagreement,error)[0,1])
            if len(error)>2 and disagreement.std()>0 and error.std()>0 else None)
    out = folder/'evaluation'
    out.mkdir(exist_ok=False)
    np.savez(out/'predictions.npz',ids=np.array(ids),quality=quality,**outputs)
    np.savez(out/'uniform.npz',ids=np.array(ids),**uniform)
    save(out/'report.json',dict(gain_db=gain,lock_sha256=digest(lock),results=report,
        pairs_sha256=digest(folder/'pairs.json'),
        positions_without_extra_clipping=int((quality[...,0]==quality[...,1]).sum()),
        note='No test ratings. Predictions only.' if report is None else 'Paired local evaluation.'))
    print('Predictions only' if report is None else 'Paired report saved')


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('root',type=Path)
    parser.add_argument('stage',choices=['prepare','lock','evaluate'])
    parser.add_argument('--gain',type=int,choices=(6,12,18),default=12)
    args = parser.parse_args()
    run(args.root,args.stage,args.gain)
