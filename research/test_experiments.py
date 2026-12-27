"""Controlled software fixtures only. No AVI participant data or study results."""
import csv
import hashlib
import json
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path
import numpy as np

from baseline.model import Baseline
from dataset.validate import FIELDS,LABELS,read,load_split
from experiments.aggregation import (SEEDS,weights,training_scale,summarize,conditions,
                                     pcm_pair,select,variants)
from experiments.statistics import paired
from experiments.run import run,predict_pair,test_ratings as load_ratings


class ExperimentTests(unittest.TestCase):
    def setUp(self):
        self.rng = np.random.default_rng(13)

    def test_actual_bound(self):
        q = self.rng.random((10000,6))
        u = self.rng.random(q.shape)
        pred = self.rng.normal(size=q.shape)
        w,flags = weights(q,u,10)
        np.testing.assert_allclose(w.sum(-1),1)
        self.assertFalse(flags.any())
        self.assertTrue(np.all((w>=.7/6)&(w<=.7/6+.3)))
        self.assertTrue(np.all(abs(((w-1/6)*pred).sum(-1))<=.25*np.ptp(pred,axis=-1)+1e-12))

    def test_manuscript_example(self):
        w = weights([1,1,1,.5,1,1],np.zeros(6),0)[0]
        p = np.array([3,3,3,4,3,3],float)
        self.assertAlmostEqual(w[3],.14418465227817745)
        self.assertAlmostEqual((w@p-3)**2,.02078921395257894)
        self.assertAlmostEqual((w@p-p.mean())**2,.0005054409709642358)
        self.assertTrue((w@p-3)**2 < (p.mean()-3)**2)
        self.assertTrue((w@p-p.mean())**2 > 0)

    def test_fallback(self):
        w,flag = weights(np.zeros(6),np.arange(6),10)
        self.assertTrue(flag)
        np.testing.assert_allclose(w,1/6)
        with self.assertRaises(ValueError): weights(np.ones(6)*np.nan,np.ones(6),1)

    def test_pcm(self):
        x = np.array([0,.1,.99,-.5])
        changed,q = pcm_pair(x)
        np.testing.assert_allclose(changed,[0,.1*10**.6,1,-1])
        np.testing.assert_allclose(q,[.75,.5])
        np.testing.assert_allclose(x,[0,.1,.99,-.5])
        for bad in [np.array([]),np.array([np.inf]),np.array([1.2]),np.array([1])]:
            with self.assertRaises(ValueError): pcm_pair(bad)

    def test_head_variance(self):
        scale = training_scale(np.ones((4,5)))
        h = np.ones((2,5,6,32,5))
        self.assertTrue(np.all(summarize(h,scale)[1]==0))
        h[0,1,2,3,4] += 1
        self.assertGreater(summarize(h,scale)[1][0,1,2],0)

    def test_tie_and_positions(self):
        h = np.ones((3,5,6,32,5))
        q = np.ones((3,6,2))
        data = conditions(h,h+1,q,np.ones(5))
        cfg = select(data,np.ones((3,5)))
        self.assertEqual(cfg['penalty'],0)
        np.testing.assert_array_equal(data[0][0,0,1:,:,0]-1,np.eye(6))
        predictions,_ = variants(data,cfg)
        for p in predictions.values():
            np.testing.assert_allclose(p,predictions['equal'])

    def test_model_equivalence(self):
        model = Baseline((5,3,4),hidden=8)
        xs = [self.rng.normal(size=(2,6,n)) for n in (5,3,4)]
        other = -xs[1]
        clean,damaged,_ = predict_pair(model,xs,other,np.ones((2,6,2)))
        for j in range(6):
            chunk = xs[1].copy()
            chunk[:,j] = other[:,j]
            explicit = 1+4*model.forward([xs[0],chunk,xs[2]])[0]
            assembled = clean.copy()
            assembled[:,j] = damaged[:,j]
            np.testing.assert_allclose(explicit,assembled)

    def test_bootstrap(self):
        x = np.ones((10,2))
        y = x.copy()
        y[:,1] = .5
        report = paired(x,y)
        self.assertEqual(report['damaged_ci95'],[.5,.5])
        self.assertTrue(report['both_criteria'])
        self.assertFalse(paired(y,x)['positive_interval'])
        y[:,0] = 1.02
        self.assertFalse(paired(x,y)['both_criteria'])
        self.assertFalse(paired(x*0,y)['clean_guardrail_pass'])
        self.assertFalse(paired(x,x)['positive_interval'])

    def test_blind(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)/'results.csv'
            self.assertIsNone(load_ratings(p,['a']))
            with p.open('w',newline='') as out:
                csv.writer(out).writerows([['participant',*LABELS],['a',1,2,3,4,5]])
            with self.assertRaises(ValueError): load_ratings(p,['b'])

    def test_end_to_end(self):
        widths = dict(video=4,audio=3,text=2)
        counts = dict(train=3,validation=2,test=2)
        def model(seed=11): return Baseline(tuple(widths.values()),hidden=8,seed=seed)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            lines = [FIELDS]
            for split,size in counts.items():
                for i in range(size):
                    pid = split+str(i)
                    for j in range(1,7):
                        path = root/f'{pid}-{j}.npz'
                        np.savez(path,**{k:self.rng.normal(size=(4,w)) for k,w in widths.items()})
                        np.save(path.with_suffix('.pcm.npy'),self.rng.uniform(-.6,.6,200))
                        labels = ['']*5 if split=='test' else [2+i]*5
                        lines.append([pid,split,j,path.name,hashlib.sha256(path.read_bytes()).hexdigest(),*labels])
            with (root/'manifest.csv').open('w',newline='') as file:
                csv.writer(file).writerows(lines)
            for seed in SEEDS:
                path = root/'runs'/f'seed-{seed}'
                path.mkdir(parents=True)
                np.savez(path/'best.npz',**model(seed).params)
            with patch('experiments.run.read',lambda p:read(p,counts)), patch(
                'experiments.run.load_split',lambda people,s,seen:load_split(people,s,widths,seen)
            ), patch('experiments.run.Baseline',model):
                run(root,'prepare',12)
                folder = root/'gain-12'
                for key,info in json.loads((folder/'pairs.json').read_text()).items():
                    # A test-only numeric stand-in for an external acoustic encoder.
                    x = np.load(folder/(key+'.pcm.npy'))
                    np.savez(folder/(key+'.encoded.npz'),pcm_sha256=info['damaged'],
                             audio=np.array([[x.mean(),x.min(),x.max()]]))
                run(root,'lock',12)
                with self.assertRaises(FileExistsError): run(root,'lock',12)
                with (root/'heldout.csv').open('w',newline='') as file:
                    csv.writer(file).writerows([['participant',*LABELS],['test1',2,2,2,2,2],['test0',3,3,3,3,3]])
                run(root,'evaluate',12)
                report = json.loads((folder/'evaluation/report.json').read_text())['results']
                self.assertEqual(report['primary']['participants'],2)
                self.assertEqual(len(report['metrics']),7)
                self.assertEqual(len(report['all_six_damaged_mse']),7)
                self.assertEqual(report['total_participant_conditions'],14)
                (root/'runs/seed-11/best.npz').write_bytes(b'changed')
                with self.assertRaisesRegex(ValueError,'checkpoint'): run(root,'evaluate',12)
