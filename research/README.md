# AJNA interview aggregation experiment

Run from research using Python 3.11 in a clean environment.

    python -m pip install -r requirements.txt
    python -B -m unittest -q test_reproduction test_experiments
    python -B manuscript/enumerate_errors.py

The final command regenerates manuscript/grid.csv. The 729 possible six-answer patterns are evaluated five times. These are constructed scores, not interview recordings. For each quality setting, the all group combines the zero and nonzero residual groups. Use quality 0.5 to reproduce the review table.

The weighting function is in experiments/aggregation.py. The baseline operates on precomputed embeddings. The separate benchmark runner requires authorized inputs. Neither participant data nor fitted models are provided. These tests cannot establish an accuracy improvement over a real interview benchmark.
