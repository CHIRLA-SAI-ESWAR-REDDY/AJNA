"""Run an offline experiment on authorized, labeled recording-quality windows."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"backend/src"))
from eval_engine.core.fusion.attention_review import experiment

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest",type=Path)
    args = parser.parse_args()
    records = [json.loads(s) for s in args.manifest.read_text(encoding="utf-8-sig").splitlines() if s.strip()]
    print(json.dumps(experiment(records),indent=2,allow_nan=False))
