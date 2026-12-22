from typing import List
from .answer_evaluator import AnswerEvaluator


class NLPEngine:
    def __init__(self):
        self.evaluator = AnswerEvaluator()
        self.segments_buffer = []
        self.current_question = ""
        self.expected_concepts = []

    def set_context(self, question: str, expected_concepts: List[str]):
        self.current_question = question
        self.expected_concepts = expected_concepts
        self.segments_buffer = []

    def process_segment(self, segment: str, asr_confidence: float = 1.0):
        self.segments_buffer.append(segment)
        full_answer = " ".join(self.segments_buffer)
        
        eval_result = self.evaluator.evaluate(
            question=self.current_question,
            expected_concepts=self.expected_concepts,
            answer=full_answer,
            asr_confidence=asr_confidence
        )
        
        return eval_result
