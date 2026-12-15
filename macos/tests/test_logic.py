import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

from engine.audio import INPUT_RATE, fit_speed, normalize_reference, read_audio, write_wav
from engine.timeline import load_script, parse_time, render
from engine.transcribe import ASREngine, apply_corrections
from engine.voices import BUILTIN_VOICE_NAME, default_voice, get_voice, import_voice


class StubEngine:
    model_name = "stub"

    def __init__(self):
        self.calls = []

    def run(self, text, voice, style, seed):
        self.calls.append((text, voice, style, seed))
        return np.full(9_600, 0.1, dtype=np.float32)


class LogicTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.home_patch = patch.dict(os.environ, {"TY_VOICE_MAC_HOME": str(self.root / "home")})
        self.home_patch.start()

    def tearDown(self):
        self.home_patch.stop()
        self.temp.cleanup()

    def test_parse_time_and_text_script(self):
        self.assertEqual(parse_time("00:01:02,500"), 62.5)
        self.assertEqual(
            load_script(text="第一句。第二句！")["lines"],
            [{"text": "第一句。"}, {"text": "第二句！"}],
        )

    def test_corrections_are_deterministic(self):
        self.assertEqual(apply_corrections("鸟儿来了", {"鸟儿": "妮儿"}), "妮儿来了")

    def test_builtin_voice_is_installed_without_overwriting_an_existing_choice(self):
        assets = self.root / "sample"
        assets.mkdir()
        write_wav(assets / "短视频up主男青年.wav", np.full(48000, 0.2), INPUT_RATE)
        (assets / "ref.txt").write_text("测试参考。", encoding="utf-8")
        with patch("engine.voices.BUILTIN_ASSET_DIR", assets):
            self.assertEqual(default_voice(), BUILTIN_VOICE_NAME)
            voice = get_voice(BUILTIN_VOICE_NAME)
            self.assertEqual(voice["ref_text"], "测试参考。")
            self.assertEqual(read_audio(voice["ref_audio"])[1], INPUT_RATE)
            import_voice("甲", voice["ref_audio"], transcript="甲", set_as_default=True)
            self.assertEqual(default_voice(), "甲")

    def test_import_transcribes_selected_interval_only(self):
        source = self.root / "ref.wav"
        write_wav(source, np.full(INPUT_RATE * 4, 0.2), INPUT_RATE)
        with patch.object(ASREngine, "transcribe", return_value="片段") as call:
            import_voice("测试", source, start=1, seconds=2, transcribe=True)
            self.assertEqual(len(call.call_args.args[0]), INPUT_RATE * 2)
        self.assertEqual(get_voice("测试")["ref_text"], "片段")
        with self.assertRaises(ValueError):
            import_voice("测试", source, transcript="覆盖")

    def test_damaged_tokenizer_fails_before_inference(self):
        from engine.models import TTS, problems
        self.assertIn(str(self.root / "speech_tokenizer/model.safetensors"), problems(TTS, self.root))

    def test_fit_speed_shortens_audio_and_reports_hard_deadline(self):
        audio = np.sin(np.linspace(0, 10, 48_000)).astype(np.float32)
        fitted, speed, too_long = fit_speed(audio, 48_000, 47_000)
        self.assertFalse(too_long)
        self.assertGreater(speed, 1)
        self.assertLessEqual(len(fitted), 47_000)

        unchanged, speed, too_long = fit_speed(audio, 48_000, 24_000)
        self.assertTrue(too_long)
        self.assertEqual(speed, 1)
        self.assertEqual(len(unchanged), len(audio))

    def test_write_wav_uses_wav_format_for_temp_file(self):
        target = self.root / "voice.wav"
        write_wav(target, np.zeros(INPUT_RATE // 10, dtype=np.float32), INPUT_RATE)
        self.assertTrue(target.is_file())
        self.assertEqual(target.read_bytes()[:4], b"RIFF")

    def test_normalize_reference_limits_source_duration_before_resampling(self):
        source = np.full(44_100 * 2, 0.2, dtype=np.float32)
        normalized = normalize_reference(source, 44_100, max_seconds=2)
        self.assertEqual(len(normalized), INPUT_RATE * 2)

    def test_script_duration_accepts_srt_time_format(self):
        spec = load_script(text="第一句。")
        spec["duration"] = "00:00:02"
        self.assertEqual(parse_time(spec["duration"]), 2)

    def test_render_uses_each_lines_voice_and_reuses_cache(self):
        source = self.root / "ref.wav"
        write_wav(source, np.full(24_000, 0.1, dtype=np.float32), 24_000)
        import_voice("甲", source, transcript="参考甲", set_as_default=True)
        import_voice("乙", source, transcript="参考乙")

        spec = {
            "lines": [
                {"text": "第一句。", "voice": "甲"},
                {"text": "第二句。", "voice": "乙"},
            ]
        }
        engine = StubEngine()
        output = self.root / "render"
        first = render(spec, output, engine=engine)
        second = render(spec, output, engine=engine)

        self.assertEqual([call[1] for call in engine.calls], ["甲", "乙"])
        self.assertEqual(first["cached"], 0)
        self.assertEqual(second["cached"], 2)
        self.assertEqual(second["lines"], 2)
        report = json.loads(Path(second["report"]).read_text(encoding="utf-8"))
        self.assertEqual([row["voice"] for row in report["lines"]], ["甲", "乙"])
        self.assertTrue(all(row["hit"] for row in report["lines"]))

    def test_render_adds_pauses_between_lines_but_not_after_the_last(self):
        source = self.root / "ref.wav"
        write_wav(source, np.full(24_000, 0.1, dtype=np.float32), 24_000)
        import_voice("甲", source, transcript="参考甲", set_as_default=True)
        output = self.root / "render"
        result = render(
            {"lines": [{"text": "第一句。"}, {"text": "第二句。"}]},
            output,
            engine=StubEngine(),
        )

        self.assertAlmostEqual(result["seconds"], 0.2 + 0.28 + 0.2, places=3)

    def test_asr_uses_float32_and_local_model_files(self):
        from types import SimpleNamespace
        from unittest.mock import MagicMock

        fake_torch = SimpleNamespace(float32=object())
        fake_transformers = SimpleNamespace(
            AutoModelForMultimodalLM=MagicMock(),
            AutoProcessor=MagicMock(),
        )
        fake_transformers.AutoModelForMultimodalLM.from_pretrained.return_value = SimpleNamespace(device="mps")
        engine = ASREngine(model_name=str(self.root.resolve()))
        with patch.dict("sys.modules", {"torch": fake_torch, "transformers": fake_transformers}):
            engine._load()
        fake_transformers.AutoProcessor.from_pretrained.assert_called_once_with(
            engine.model_name,
            local_files_only=True,
        )
        fake_transformers.AutoModelForMultimodalLM.from_pretrained.assert_called_once_with(
            engine.model_name,
            dtype=fake_torch.float32,
            device_map="auto",
            local_files_only=True,
        )


if __name__ == "__main__":
    unittest.main()
