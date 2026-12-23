import base64
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from engine.fenrir_narration import synthesize


class FenrirNarrationTests(unittest.TestCase):
    def test_only_spoken_words_reach_fenrir_and_resume_reuses_the_wav(self):
        voice = "Vì sao kênh đào cũng là đường phố?"
        shots = [{"id": "SHOT_01", "voice": voice}]
        audio = {"mimeType": "audio/L16;rate=24000",
                 "data": base64.b64encode(bytes(480)).decode()}
        result = {"candidates": [{"finishReason": "STOP",
                                  "content": {"parts": [{"inlineData": audio}]}}]}
        with tempfile.TemporaryDirectory() as folder, patch.dict("os.environ", {"GEMINI_API_KEY": "test"}):
            with patch("urllib.request.urlopen", return_value=io.BytesIO(json.dumps(result).encode())) as send:
                synthesize(Path(folder), shots)
                synthesize(Path(folder), shots)
            send.assert_called_once()
            request = json.loads(send.call_args.args[0].data)
            self.assertEqual(request["contents"][0]["parts"], [{"text": voice}])
            speech = request["generationConfig"]["speechConfig"]
            self.assertEqual(speech["voiceConfig"]["prebuiltVoiceConfig"]["voiceName"], "Fenrir")
