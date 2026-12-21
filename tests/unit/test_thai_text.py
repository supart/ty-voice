import json
import sys
import tempfile
import unittest
import numpy as np
import soundfile as sf
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'engine'))

from thai_text import normalize_text, suggested_spoken, reject_oversized_unsegmented, contains_thai
from timeline import prepare, render, load_script, fit


class StubEngine:
    def run(self, text, style='', seed=42, ref=None, transcript='', adapter='base'):
        return np.sin(np.arange(4800, dtype=np.float32) * 0.03) * 0.1


class RecordingEngine:
    def __init__(self):
        self.calls = []

    def run(self, text, style='', seed=42, ref=None, transcript='', adapter='base'):
        self.calls.append(dict(text=text,style=style,seed=seed,ref=ref,
                              transcript=transcript,adapter=adapter))
        scale = 0.1 + int.from_bytes(text.encode('utf-8')[:4].ljust(4,b'\0'),'big') % 100 / 1000
        return np.sin(np.arange(4800, dtype=np.float32) * 0.03) * scale


class ThaiTextTests(unittest.TestCase):
    def test_thai_import_takes_precedence_over_empty_voice_slot(self):
        name = '泰语自然女声'
        with tempfile.TemporaryDirectory() as folder:
            sample = Path(folder) / 'authorized.wav'
            sample.write_bytes(b'test reference')
            with patch('timeline.profiles', return_value={name: (folder, {})}), patch(
                'timeline.resolve', return_value=('自然', sample, 'สวัสดี', 42)
            ):
                (row, _, _, reference, transcript, _), = prepare(
                    {'voice': name, 'lines': [{'text': 'ยินดีต้อนรับ'}]}, None, '')
            self.assertEqual(reference, sample)
            self.assertEqual(transcript, 'สวัสดี')
            self.assertFalse(row['zero_shot'])

    def test_plain_thai_text_does_not_split_combining_marks_at_character_limit(self):
        text = 'ก' * 120 + 'ินข้าว'
        self.assertEqual(load_script(text=text)['lines'], [{'text': text}])

    def test_nfc_preserves_thai_marks_spaces_and_punctuation(self):
        sample = 'กำลังหาอะไหล่ เจ เอ็ม ซี อยู่ไหมคะ?!'
        self.assertEqual(normalize_text(sample), sample)
        self.assertTrue(contains_thai(sample))
        self.assertFalse(contains_thai('Astra GPT-6.3'))

    def test_thai_text_without_adapter_automatically_selects_siangtts(self):
        script = {'lines': [
            {'text': 'สวัสดีค่ะ', 'spoken': 'สวัสดีค่ะ'},
        ]}
        with patch('timeline.adapter_status', return_value={
            'available': True, 'sha256': 'test',
        }):
            (row, _, _, _, _, _), = prepare(script, None, '')
        self.assertEqual(row['adapter'], 'siang-th')
        self.assertEqual(row['language'], 'th')

    def test_thai_language_without_adapter_automatically_selects_siangtts(self):
        script = {'language': 'th', 'lines': [{'text': 'TY Voice'}]}
        with patch('timeline.adapter_status', return_value={
            'available': True, 'sha256': 'test',
        }):
            (row, _, _, _, _, _), = prepare(script, None, '')
        self.assertEqual(row['adapter'], 'siang-th')
        self.assertEqual(row['language'], 'th')

    def test_thai_spoken_text_also_triggers_automatic_routing(self):
        script = {'lines': [{'text': 'Welcome', 'spoken': 'ยินดีต้อนรับ'}]}
        with patch('timeline.adapter_status', return_value={
            'available': True, 'sha256': 'test',
        }):
            (row, _, _, _, _, _), = prepare(script, None, '')
        self.assertEqual(row['adapter'], 'siang-th')
        self.assertEqual(row['language'], 'th')

    def test_dictionary_only_applies_approved_entries(self):
        with patch('thai_text.dictionary', return_value={
            'entries': [
                {'source': 'JMC', 'reading': 'เจ เอ็ม ซี', 'approved': False},
                {'source': 'GPS', 'reading': 'จี พี เอส', 'approved': True},
            ],
        }):
            self.assertEqual(suggested_spoken('JMC และ GPS'), 'JMC และ จี พี เอส')

    def test_explicit_spoken_and_original_text_remain_separate(self):
        spec = {
            'language': 'th', 'adapter': 'siang-th',
            'voice': '泰语自然女声',
            'lines': [{
                'text': 'กำลังหาอะไหล่รถบรรทุก JMC อยู่ไหมคะ',
                'spoken': 'กำลังหาอะไหล่รถบรรทุก เจ เอ็ม ซี อยู่ไหมคะ  ',
                'style': '亲切自然',
            }],
        }
        (record, _, _, reference, _, _), = prepare(spec, None, '')
        self.assertEqual(record['text'], spec['lines'][0]['text'])
        self.assertEqual(record['spoken'], spec['lines'][0]['spoken'])
        self.assertEqual(record['adapter'], 'siang-th')
        self.assertIsNone(reference)

    def test_thai_director_style_does_not_change_tts_cache_key(self):
        row = {'text': 'สวัสดีค่ะ', 'spoken': 'สวัสดีค่ะ'}
        common = {'adapter': 'siang-th', 'voice': '泰语自然女声', 'lines': [row]}
        first = prepare(dict(common, style='商业风格'), None, '')
        second = prepare(dict(common, style='工程解说'), None, '')
        self.assertEqual(first[0][-1], second[0][-1])

    def test_explicit_cli_adapter_overrides_script_adapter(self):
        spec = {
            'language': 'th', 'adapter': 'base',
            'lines': [{'text': 'สวัสดีค่ะ', 'spoken': 'สวัสดีค่ะ'}],
        }
        row, = prepare(spec, None, '', adapter_override='siang-th')
        self.assertEqual(row[0]['adapter'], 'siang-th')

    def test_explicit_base_adapter_overrides_thai_detection(self):
        script = {'lines': [{'text': 'สวัสดีค่ะ', 'spoken': 'สวัสดีค่ะ'}]}
        (row, _, _, _, _, _), = prepare(script, None, '', adapter_override='base')
        self.assertEqual(row['adapter'], 'base')
        self.assertEqual(row['language'], 'th')

    def test_thai_base_ab_uses_no_existing_chinese_voice(self):
        spec = {
            'language': 'th', 'adapter': 'base',
            'lines': [{'text': 'สวัสดีค่ะ', 'spoken': 'สวัสดีค่ะ'}],
        }
        (row, _, _, reference, _, _) , = prepare(spec, None, '')
        self.assertIsNone(row['voice'])
        self.assertIsNone(reference)

    def test_invalid_adapter_is_rejected_before_cached_audio_can_mask_it(self):
        spec = {
            'language': 'th', 'adapter': 'siang-th',
            'lines': [{'text': 'สวัสดีค่ะ', 'spoken': 'สวัสดีค่ะ'}],
        }
        with patch('timeline.adapter_status', return_value={
            'available': False, 'reason': 'test checksum failure',
        }):
            with self.assertRaises(FileNotFoundError):
                prepare(spec, None, '')

    def test_unsegmented_oversized_sentence_requires_human_boundary(self):
        with self.assertRaises(ValueError):
            reject_oversized_unsegmented('สวัสดี' * 80, 1)

    def test_long_text_with_existing_pause_is_left_intact(self):
        sample = 'สวัสดี ' * 80
        reject_oversized_unsegmented(sample, 1)

    def test_old_json_director_script_without_adapter_remains_base(self):
        with tempfile.TemporaryDirectory() as target:
            legacy=Path(target)/'legacy.json'
            legacy.write_text(json.dumps({'duration': 3, 'lines': [
                {'start': 0, 'end': 3, 'text': '这是一句旧版中文稿。'}
            ]}, ensure_ascii=False),encoding='utf-8')
            script = load_script(path=legacy)
        (row, _, _, reference, transcript, _), = prepare(script, None, '')
        self.assertEqual(row['adapter'], 'base')
        self.assertEqual(row['language'], 'auto')
        self.assertEqual(row['text'], '这是一句旧版中文稿。')
        self.assertIsNotNone(reference)

    def test_zh_and_en_zero_shot_scripts_can_disable_default_voice_reference(self):
        for language, sample in [('zh','你好，欢迎使用。'),('en','Welcome to TY Voice.')]:
            with self.subTest(language=language):
                (record, _, _, reference, _, _), = prepare({
                    'language': language, 'zero_shot': True, 'seed': 23,
                    'lines': [{'text': sample}],
                }, None, '')
                self.assertIsNone(reference)
                self.assertIsNone(record['voice'])
                self.assertTrue(record['zero_shot'])
                self.assertEqual(record['seed'], 23)

    def test_script_seed_is_default_and_line_seed_overrides_it(self):
        spec = {
            'language': 'en', 'seed': 23,
            'lines': [{'text': 'First sentence.'},
                      {'text': 'Second sentence.', 'seed': 91}],
        }
        prepared = prepare(spec, None, '')
        self.assertEqual([item[0]['seed'] for item in prepared], [23,91])

    def test_no_reference_single_voice_reuses_first_clip_as_anchor_and_caches_dependents(self):
        with tempfile.TemporaryDirectory() as target:
            out = Path(target)
            engine = RecordingEngine()
            spec = {
                'language': 'en', 'zero_shot': True, 'seed': 23,
                'lines': [
                    {'text': 'Welcome to TY Voice.', 'spoken': 'Welcome to TY Voice.'},
                    {'text': 'Find the right machine for your work.', 'spoken': 'Find the right machine for your work.'},
                    {'text': 'Contact our team today.', 'spoken': 'Contact our team today.'},
                ],
            }
            result = render(spec, out, engine=engine)
            self.assertEqual(result['status'], 'ready')
            self.assertEqual(len(engine.calls), 3)
            anchor_call = engine.calls[0]
            self.assertIsNone(anchor_call['ref'])
            for call in engine.calls[1:]:
                self.assertEqual(Path(call['ref']), Path(engine.calls[1]['ref']))
                self.assertTrue(Path(call['ref']).is_file())
                self.assertEqual(call['transcript'], anchor_call['text'])
                self.assertEqual(call['seed'], 23)
            report = json.loads((out/'时间对齐报告.json').read_text(encoding='utf-8'))
            self.assertEqual(report['voice_anchors'][0]['line'], 1)
            self.assertEqual([row['anchor_line'] for row in report['lines']], [1,1,1])
            self.assertTrue(all(row['reference_mode']=='shared_anchor' for row in report['lines']))

            cached = render(spec, out, engine=engine)
            self.assertEqual(cached['cached'], 3)
            self.assertEqual(len(engine.calls), 3)

            changed_anchor = dict(spec)
            changed_anchor['lines'] = [dict(spec['lines'][0], text='Welcome back to TY Voice.',
                                            spoken='Welcome back to TY Voice.'),
                                       *spec['lines'][1:]]
            render(changed_anchor, out, engine=engine)
            self.assertEqual(len(engine.calls), 6)

    def test_rendered_director_script_preserves_top_level_seed_and_zero_shot_inheritance(self):
        with tempfile.TemporaryDirectory() as target:
            out = Path(target)
            spec = {
                'language': 'en', 'zero_shot': True, 'seed': 23,
                'lines': [
                    {'text': 'First sentence.', 'spoken': 'First sentence.'},
                    {'text': 'Second sentence.', 'spoken': 'Second sentence.',
                     'seed': 91, 'zero_shot': True},
                ],
            }
            result = render(spec, out, engine=RecordingEngine())
            self.assertEqual(result['status'], 'ready')
            director_path = out/'配音导演稿.json'
            saved = json.loads(director_path.read_text(encoding='utf-8'))
            self.assertEqual(saved['seed'], 23)
            self.assertTrue(saved['zero_shot'])
            self.assertNotIn('seed', saved['lines'][0])
            self.assertNotIn('zero_shot', saved['lines'][0])
            self.assertEqual(saved['lines'][1]['seed'], 91)
            self.assertTrue(saved['lines'][1]['zero_shot'])

            reference = out/'reference.wav'
            reference.write_bytes(b'test reference')
            saved['seed'] = 31
            saved['zero_shot'] = False
            with patch('timeline.default_voice', return_value='test-voice'), patch(
                'timeline.resolve',
                return_value=('test sample', reference, 'Reference transcript.', 42),
            ):
                prepared = prepare(saved, None, '')
            self.assertEqual([item[0]['seed'] for item in prepared], [31, 91])
            self.assertEqual([item[0]['zero_shot'] for item in prepared], [False, True])
            self.assertIsNotNone(prepared[0][3])
            self.assertIsNone(prepared[1][3])

    def test_fit_preserves_waveform_and_never_applies_post_synthesis_speed_change(self):
        audio = np.linspace(-0.5, 0.5, 4800, dtype=np.float32)
        with patch('timeline.ff', create=True,
                   side_effect=AssertionError('post-synthesis filter called')):
            unchanged, speed, too_long = fit(audio, 2400)
            within_slot, within_speed, within_timing = fit(audio, 4800)
        np.testing.assert_array_equal(unchanged, audio)
        np.testing.assert_array_equal(within_slot, audio)
        self.assertEqual(speed, 1.0)
        self.assertEqual(within_speed, 1.0)
        self.assertTrue(too_long)
        self.assertFalse(within_timing)

    def test_render_keeps_overlong_take_intact_and_reports_timing_conflict(self):
        with tempfile.TemporaryDirectory() as target:
            out = Path(target)
            engine = StubEngine()
            result = render({
                'duration': 0.05,
                'lines': [{
                    'start': 0, 'end': 0.05,
                    'text': '这句音频比镜头长。', 'spoken': '这句音频比镜头长。',
                }],
            }, out, engine=engine)
            report = json.loads((out/'时间对齐报告.json').read_text(encoding='utf-8'))
            take, _ = sf.read(out/'分句音频'/'001.wav', dtype='float32')
            master, _ = sf.read(out/'完整试听_待调整.wav', dtype='float32')
            self.assertEqual(result['status'], 'needs_timing')
            self.assertEqual(len(take), 4800)
            self.assertEqual(len(master), 4800)
            self.assertEqual(report['lines'][0]['speed'], 1.0)
            self.assertEqual(report['lines'][0]['raw_seconds'], 0.1)
            self.assertEqual(report['lines'][0]['end'], 0.1)
            self.assertEqual(report['conflicts'][0]['reason'], '超过可用时长')
            self.assertEqual(report['conflicts'][0]['overflow'], 0.05)

    def test_thai_unreferenced_lines_share_one_adapter_anchor(self):
        with tempfile.TemporaryDirectory() as target:
            engine = RecordingEngine()
            with patch('timeline.adapter_status', return_value={
                'available': True, 'sha256': 'test',
            }):
                render({
                    'language': 'th',
                    'lines': [
                        {'text': 'สวัสดีค่ะ', 'spoken': 'สวัสดีค่ะ'},
                        {'text': 'ยินดีต้อนรับค่ะ', 'spoken': 'ยินดีต้อนรับค่ะ'},
                    ],
                }, Path(target), engine=engine)
            self.assertEqual([call['adapter'] for call in engine.calls],
                             ['siang-th','siang-th'])
            self.assertIsNone(engine.calls[0]['ref'])
            self.assertTrue(Path(engine.calls[1]['ref']).is_file())
            self.assertEqual(engine.calls[1]['transcript'], engine.calls[0]['text'])

    def test_base_script_keeps_legacy_chinese_srt_name(self):
        with tempfile.TemporaryDirectory() as target:
            result = render(
                {'lines': [{'text': '中文回归测试。', 'spoken': '中文回归测试。'}]},
                Path(target), engine=StubEngine())
            subtitle = Path(target) / '中文字幕.srt'
            self.assertEqual(result['status'], 'ready')
            self.assertTrue(subtitle.is_file())
            self.assertTrue(subtitle.read_bytes().startswith(b'\xef\xbb\xbf'))

    def test_thai_script_writes_utf8_thai_srt(self):
        text='กำลังหาอะไหล่รถบรรทุก JMC อยู่ไหมคะ'
        with tempfile.TemporaryDirectory() as target:
            result = render(
                {'language': 'th', 'adapter': 'siang-th', 'lines': [
                    {'text': text, 'spoken': 'กำลังหาอะไหล่รถบรรทุก JMC อยู่ไหมคะ'}
                ]},
                Path(target), engine=StubEngine())
            subtitle = Path(target) / '字幕.srt'
            content = subtitle.read_text(encoding='utf-8-sig')
            self.assertEqual(result['status'], 'ready')
            self.assertIn(text, content)
            self.assertIn(b'\xe0\xb8', subtitle.read_bytes())

    def test_thai_text_without_language_writes_thai_srt_and_routes_lora(self):
        text='กำลังหาอะไหล่รถบรรทุก JMC อยู่ไหมคะ'
        with tempfile.TemporaryDirectory() as target:
            with patch('timeline.adapter_status', return_value={
                'available': True, 'sha256': 'test',
            }):
                result = render(
                    {'lines': [{'text': text}]},
                    Path(target), engine=StubEngine())
            report = json.loads((Path(target) / '时间对齐报告.json').read_text(encoding='utf-8'))
            self.assertEqual(result['status'], 'ready')
            self.assertTrue((Path(target) / '字幕.srt').is_file())
            self.assertEqual(report['lines'][0]['adapter'], 'siang-th')


if __name__ == '__main__':
    unittest.main()
