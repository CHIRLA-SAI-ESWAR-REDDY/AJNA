"""Regression tests for saved session reports."""
import unittest
from eval_engine.api.routes.reports import summarize


def capture(samples=0, frames=0, segments=None):
    return dict(counts=dict(samples=samples,frames=frames,no_face=frames,multiple=0),
                segments=segments or [], closed=True, asr=True)


class ReportTests(unittest.TestCase):
    def test_no_camera_is_not_a_flag(self):
        result = summarize([capture(16000)], 'proctoring')
        self.assertIsNone(result['no_face'])
        self.assertIsNone(result['multiple'])

    def test_no_reference_has_no_score(self):
        result = summarize([capture(16000, segments=[dict(text='hello',seconds=1)])], 'interview')
        self.assertIsNone(result['mean_segment_similarity'])

    def test_reconnection_offsets_do_not_mutate_source(self):
        a = capture(32000, segments=[dict(text='hello world',seconds=1.5)])
        b = capture(16000, segments=[dict(text='again',seconds=.5)])
        result = summarize([a,b], 'communication')
        self.assertEqual(result['words_per_minute'],60)
        self.assertEqual(result['transcript'][1]['seconds'],2.5)
        self.assertEqual(b['segments'][0]['seconds'],.5)

    def test_no_speech_no_rate(self):
        self.assertIsNone(summarize([capture(32000)], 'communication')['words_per_minute'])

    def test_partial_capture(self):
        a = capture()
        a.update(closed=False,asr=False)
        result = summarize([a], 'interview')
        self.assertTrue(result['capture_pending'])
        self.assertTrue(result['transcription_unavailable'])
