"""Strict local data contract. Reads only an explicitly supplied study folder."""
import argparse
import csv
import hashlib
from pathlib import Path
import numpy as np

LABELS = ('mean_rating_Integr','mean_rating_Colleg','mean_rating_Soc_vers',
          'mean_rating_dev_orient','mean_rating_hirea')
WIDTHS = dict(video=1152, audio=768, text=4096)
COUNTS = dict(train=450, validation=64, test=130)
FIELDS = ['participant','split','question','features','sha256',*LABELS]


def read(root, counts=None):
    root = Path(root).resolve()
    counts = COUNTS if counts is None else counts
    people, hashes = {}, set()
    with (root/'manifest.csv').open(encoding='utf-8-sig', newline='') as file:
        rows = csv.DictReader(file)
        if rows.fieldnames != FIELDS:
            raise ValueError('Unexpected header or rating order')
        for line, row in enumerate(rows,2):
            if None in row or None in row.values():
                raise ValueError(f'Malformed row {line}')
            person, split = row['participant'], row['split']
            if not person or person.strip()!=person or split not in counts:
                raise ValueError(f'Invalid participant or split on row {line}')
            q = int(row['question'])
            if not 1 <= q <= 6:
                raise ValueError('Question outside 1..6')
            ratings = tuple(row[k] for k in LABELS)
            if split=='test' and not any(ratings):
                ratings = None
            else:
                ratings = tuple(map(float,ratings))
                if not np.isfinite(ratings).all() or min(ratings)<1 or max(ratings)>5:
                    raise ValueError('Ratings must be finite and in [1,5]')
            identity = person.casefold()
            if identity not in people:
                people[identity] = (person, split, ratings, {})
            name, group, labels, files = people[identity]
            if name != person or group != split:
                raise ValueError('Participant overlap or inconsistent ID')
            if labels != ratings or q in files:
                raise ValueError('Conflicting ratings or repeated question')
            rel = Path(row['features'])
            path = (root/rel).resolve()
            if rel.is_absolute() or not path.is_relative_to(root) or path.suffix!='.npz':
                raise ValueError('Feature path must stay inside dataset')
            digest = row['sha256'].lower()
            if len(digest)!=64 or any(c not in '0123456789abcdef' for c in digest):
                raise ValueError('Invalid SHA256')
            if digest in hashes:
                raise ValueError('Duplicate feature file')
            hashes.add(digest)
            files[q] = (path,digest)
    for split, size in counts.items():
        subset = [v for v in people.values() if v[1]==split]
        if len(subset)!=size or any(len(v[3])!=6 for v in subset):
            raise ValueError(f'{split} needs {size} participants with six answers each')
        if len({v[2] is None for v in subset})>1:
            raise ValueError('Partially labelled split')
    return people


def pool(features, widths=WIDTHS):
    result = []
    for key, width in widths.items():
        x = features[key]
        if (x.ndim!=2 or x.shape[0]==0 or x.shape[1]!=width or
                x.dtype.kind!='f' or not np.isfinite(x).all()):
            raise ValueError('Invalid '+key+' sequence')
        # Text must end at the last non-padding token.
        result.append((x[-1] if key=='text' else x.max(axis=0)).astype('float32'))
    if not all(np.isfinite(x).all() for x in result):
        raise ValueError('Overflow during pooling')
    return result


def load_split(people, split, widths=WIDTHS, seen=None):
    import io
    ids, labels, answers = [], [], []
    fingerprints = set() if seen is None else seen
    for person, group, rating, files in sorted(people.values()):
        if split!=group:
            continue
        ids.append(person)
        labels.append(rating)
        responses = []
        for q in range(1,7):
            path, digest = files[q]
            raw = path.read_bytes()
            if hashlib.sha256(raw).hexdigest()!=digest:
                raise ValueError('Feature checksum mismatch')
            with np.load(io.BytesIO(raw),allow_pickle=False) as features:
                values = pool(features,widths)
            fingerprint = hashlib.sha256(b''.join(x.tobytes() for x in values)).digest()
            if fingerprint in fingerprints:
                raise ValueError('Repeated pooled answer')
            fingerprints.add(fingerprint)
            responses.append(values)
        answers.append(responses)
    if not ids:
        raise ValueError('Empty split')
    xs = [np.stack([[a[j] for a in row] for row in answers]) for j in range(len(widths))]
    return ids, xs, None if labels[0] is None else np.asarray(labels,dtype='float32')


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('root',type=Path)
    parser.add_argument('--features',action='store_true')
    args = parser.parse_args()
    people = read(args.root)
    print('Manifest passed:',len(people),'participants')
    if args.features:
        seen = set()
        for split in COUNTS:
            ids, xs, y = load_split(people,split,seen=seen)
            print(split,len(ids),'labelled' if y is not None else 'blind')
