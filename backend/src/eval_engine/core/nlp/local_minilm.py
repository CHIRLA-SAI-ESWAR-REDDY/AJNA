"""CPU inference for the cached all-MiniLM-L6-v2 BERT encoder and mean pooling."""
from pathlib import Path
import numpy as np
from scipy.special import ndtr, softmax
from threadpoolctl import threadpool_limits


class LocalMiniLM:
    def __init__(self):
        from huggingface_hub import snapshot_download
        from safetensors.numpy import load_file
        from tokenizers import Tokenizer
        root = Path(snapshot_download("sentence-transformers/all-MiniLM-L6-v2",local_files_only=True))
        self.tokenizer = Tokenizer.from_file(str(root/"tokenizer.json"))
        self.tokenizer.no_padding()
        self.tokenizer.no_truncation()
        self.weights = load_file(str(root/"model.safetensors"))

    def forward(self, ids):
        weights = self.weights

        def linear(x,key):
            return x @ weights[key+".weight"].T + weights[key+".bias"]

        def norm(x,key):
            centered = x-x.mean(axis=1,keepdims=True)
            z = centered / np.sqrt((centered**2).mean(axis=1,keepdims=True)+1e-12)
            return z*weights[key+".weight"]+weights[key+".bias"]

        n = len(ids)
        x = norm(weights["embeddings.word_embeddings.weight"][ids]
                 + weights["embeddings.position_embeddings.weight"][:n]
                 + weights["embeddings.token_type_embeddings.weight"][0],"embeddings.LayerNorm")
        for layer in range(6):
            base = f"encoder.layer.{layer}."
            q,k,v = [linear(x,base+"attention.self."+name).reshape(n,12,32).transpose(1,0,2)
                     for name in ("query","key","value")]
            attention = softmax((q @ k.transpose(0,2,1)) / (32**.5),axis=-1)
            merged = (attention @ v).transpose(1,0,2).reshape(n,384)
            x = norm(x+linear(merged,base+"attention.output.dense"),base+"attention.output.LayerNorm")
            intermediate = linear(x,base+"intermediate.dense")
            x = norm(x+linear(intermediate*ndtr(intermediate),base+"output.dense"),base+"output.LayerNorm")
        pooled = x.mean(axis=0)
        return pooled/np.linalg.norm(pooled)

    def encode(self, texts):
        rows = []
        with threadpool_limits(limits=1,user_api="blas"):
            for text in texts:
                ids = self.tokenizer.encode(text,add_special_tokens=False).ids
                if not ids or ids.count(100)>len(ids)*.2:
                    return None
                chunks = [ids[i:i+254] for i in range(0,len(ids),254)]
                vectors = [self.forward([101,*chunk,102]) for chunk in chunks]
                mean = np.average(vectors,axis=0,weights=list(map(len,chunks)))
                rows.append(mean/np.linalg.norm(mean))
        return np.asarray(rows)
