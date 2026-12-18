import unittest,wave
from soundscape import generate
class SoundTest(unittest.TestCase):
 def test_audio(self):
  for kind in ('wind','fire','magic','impact','music'):
   with wave.open(generate(kind,.1),'rb') as w:
    self.assertEqual(w.getnframes(),2400)
    self.assertEqual(w.getframerate(),24000)
