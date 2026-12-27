# AJNA local interview validation

Use Python 3.11 with NumPy installed. From this directory run python -B -m unittest test_pilot.

Copy dataset/pilot.template.csv to dataset/private/pilot.csv (create the private folder first). Keep the filled file local. Use one anonymous code per consenting participant. Enter yes and recorded only for confirmed consent and real recordings. These declarations require human verification.

Use one scoring dimension with the same 1-5 rubric throughout. Two independent reviewers must rate each complete interview without seeing model outputs. Enter their overall scores in reviewer_a and reviewer_b. Enter six frozen model predictions in question order, independently of the reviewers. Do not substitute evaluator grades for predictions. Quality is the fraction of normalized audio samples with absolute amplitude below 0.99 for each answer. Missing audio is not a zero quality measurement. Exclude incomplete interviews and document exclusions.

Run python -B pilot.py dataset/private/pilot.csv. A negative mse_change means the quality-only rule reduced mean squared error on these participants. Report sample size, both errors, reviewer gap and fallback count. This descriptive pilot cannot establish superiority on the AVI benchmark or validate speech or vision recognition.

## Publication record

The CMT receipt confirms submission 4733 to SANKALP 2027 on 27 December 2026. Acceptance, presentation, publication and indexing remain unverified. Keep the receipt separate from public code. After acceptance follow full author registration and presentation requirements. Verify the actual paper record in IEEE Xplore before changing its status. Use the proceedings record for ISBN and check other indexes separately.

Official policy https://sankalp.iiitm.ac.in/submission
