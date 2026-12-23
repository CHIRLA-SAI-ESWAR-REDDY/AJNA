# Phase 8 — Review answer content

1. Sign in as the assigned evaluator or an administrator. Open a submitted or published assessment and expand **Review answer content** below a question.
2. For a live answer choose the live draft or a full transcript mode. Generate full transcripts in Phase 7 first for every clip in the question, including reconnects. Check the words against playback before interpreting results. The server reads submitted answers directly and combines clips in recording order.
3. Enter a reference answer and up to 20 expected concepts, one per line. Select **Analyze and save comparison**.
4. Compare the evidence with the reference. Select a correctness decision and save private notes. Reanalysis replaces that question's private comparison and clears its previous decision after confirmation. Reopen the assignment to discard unsaved changes or resolve a version conflict.
5. Enter the candidate-facing score and feedback separately. Publication excludes the reference, private analysis and decision.

## Interpretation and setup

The local NumPy encoder reads cached sentence-transformers/all-MiniLM-L6-v2 weights and tokenizer files without importing PyTorch. The backend nlp extra lists its additional dependencies. Pieces of long answers are pooled by token count. This model is intended for English. If weights are absent or too many tokens are unknown, only phrase and rule checks are available.

Cosine similarity ranges from −1 to 1. The three comparisons measure reference alignment, question relevance and average adjacent-sentence similarity. Topic continuity alone cannot establish logical coherence. The highest sentence match at or above 0.55 suggests a possible paraphrase. This threshold is provisional. An unmatched concept requires human verification. English negation, opposing-word and agreement rules can miss errors or flag valid wording. Vocabulary counts describe variety, not proficiency. The application never converts these observations into a grade.

The answer_reviews MongoDB collection stores one private snapshot per assignment and question. Re-run the comparison if the underlying transcript changes. Recalculating does not change published feedback.

Focused tests cover the local model, exact matching without a model, omissions, paraphrases, opposing terms, private review access, stale writes, missing transcripts and a recorded Whisper answer. Browser interaction, model parity against the standard runtime and subject-expert validation remain open.
