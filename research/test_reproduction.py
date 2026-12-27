import csv
import hashlib
import tempfile
import unittest
from pathlib import Path
import numpy as np
from dataset.validate import FIELDS,read,load_split,pool
from baseline.model import Baseline
from baseline.predict import export
from baseline.run import metrics,train,original_scale,folds

WIDTHS = dict(video=4,audio=3,text=2)


class Tests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.counts = dict(train=1,validation=1,test=1)
        self.rows = []
        self.rng = np.random.default_rng(11)
        for split in self.counts:
            for q in range(1,7):
                path = self.root/f"{split}{q}.npz"
                np.savez(path,**{k:self.rng.normal(size=(3,w)) for k,w in WIDTHS.items()})
                self.rows.append([split,split,q,path.name,hashlib.sha256(path.read_bytes()).hexdigest(),
                                  *(['']*5 if split=='test' else [1,2,3,4,5])])

    def data(self):
        with (self.root/'manifest.csv').open('w',newline='') as f:
            csv.writer(f).writerows([FIELDS]+self.rows)
        return read(self.root,self.counts)

    def test_pool(self):
        f = {k:np.array([[3.]*w,[1.]*w]) for k,w in WIDTHS.items()}
        self.assertEqual([x[0] for x in pool(f,WIDTHS)],[3,3,1])
        f['audio'][0,0] = np.nan
        with self.assertRaises(ValueError): pool(f,WIDTHS)

    def test_split(self):
        self.rows[6][0] = 'train'
        with self.assertRaisesRegex(ValueError,'overlap'): self.data()

    def test_missing(self):
        self.rows.pop()
        with self.assertRaisesRegex(ValueError,'six answers'): self.data()

    def test_duplicate(self):
        self.rows[7][4] = self.rows[3][4]
        with self.assertRaisesRegex(ValueError,'Duplicate'): self.data()

    def test_corrupt(self):
        self.rows[0][4] = 'f'*64
        with self.assertRaisesRegex(ValueError,'checksum'): load_split(self.data(),'train',WIDTHS)

    def test_private(self):
        self.rows[0][3] = '../outside.npz'
        with self.assertRaisesRegex(ValueError,'inside'): self.data()

    def test_scale(self):
        heads = np.full((1,6,32,5),.25)
        target = np.ones((1,5))
        self.assertEqual(metrics(original_scale(heads),target)["mse"],16*.25**2)
        self.rows[0][5] = 0
        with self.assertRaisesRegex(ValueError,"Ratings"): self.data()

    def test_folds(self):
        all_held = []
        for fit,held in folds(450,5,42):
            self.assertFalse(set(fit)&set(held))
            self.assertEqual(len(fit),360)
            all_held.extend(held)
        self.assertEqual(sorted(all_held),list(range(450)))

    def test_aggregate(self):
        heads = np.zeros((2,6,32,5))
        heads[0,0,0,:] = 192
        self.assertEqual(metrics(heads,np.zeros((2,5)))['mse'],.5)

    def test_gradients(self):
        model = Baseline(tuple(WIDTHS.values()),hidden=6)
        model.params = {k:v.astype(float) for k,v in model.params.items()}
        xs = [self.rng.normal(size=(2,6,w)) for w in WIDTHS.values()]
        y = self.rng.normal(size=(2,5))
        _,grad = model.gradients(xs,y)
        for key in ['0W','1W','2W','sharedW','sharedb','0aW','15bW','31cW','4cb']:
            w = model.params[key]
            index = np.unravel_index(abs(grad[key]).argmax(),w.shape)
            old = w[index]
            def loss(offset):
                w[index] = old+offset
                return metrics(model.forward(xs)[0],y)['mse']
            estimate = (loss(1e-6)-loss(-1e-6))/2e-6
            w[index] = old
            self.assertAlmostEqual(grad[key][index],estimate,places=7)

    def test_train(self):
        people = self.data()
        training,valid,blind = [load_split(people,s,WIDTHS) for s in self.counts]
        self.assertIsNone(blind[2])
        out = self.root/'trial'
        def fresh(): return Baseline(tuple(WIDTHS.values()),hidden=6)
        history = train(fresh(),training,valid,out,3,42)
        self.assertLess(history[-1]['mse'],history[0]['mse'])
        restored = fresh()
        with np.load(out/'best.npz',allow_pickle=False) as weights:
            restored.params = dict(weights)
        export(restored,blind[1],blind[0],out/'blind')
        with (out/'blind'/'ratings.csv').open() as saved:
            rows = list(csv.reader(saved))
            self.assertEqual(len(rows),2)
            self.assertEqual(rows[1][0],'test')
            self.assertEqual(len(rows[1]),6)
        with np.load(out/'validation.npz',allow_pickle=False) as predictions:
            np.testing.assert_allclose(original_scale(restored.forward(valid[1])[0]),predictions['heads'])


if __name__=='__main__':
    unittest.main()
