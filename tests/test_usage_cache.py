import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from PySide6.QtGui import QColor, QImage

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from monitor_events import GlobalMonitor
from usage_metrics import summarize
from usage_panel import contrast_text, money, scope_tasks, theme_from_image


def event(kind, payload, stamp):
    return json.dumps({'timestamp': stamp, 'type': kind, 'payload': payload}) + '\n'


class UsageCacheTests(unittest.TestCase):
    def test_cached_usage_resumes_without_replaying_or_storing_messages(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            log = root / 'rollout-test.jsonl'
            cache = root / 'usage_cache.json'
            first = [
                event('session_meta', {'id': 'test', 'timestamp': '2026-10-01T00:00:00Z'}, '2026-10-01T00:00:00Z'),
                event('event_msg', {'type': 'thread_settings_applied', 'thread_settings': {'model': 'gpt-6-sol'}}, '2026-10-01T00:00:01Z'),
                event('event_msg', {'type': 'user_message', 'message': 'PRIVATE TEST MESSAGE'}, '2026-10-01T00:00:02Z'),
                event('event_msg', {'type': 'task_started', 'turn_id': 'turn-1'}, '2026-10-01T00:00:03Z'),
                event('event_msg', {'type': 'token_count', 'info': {
                    'total_token_usage': {'input_tokens': 100, 'cached_input_tokens': 20,
                                          'cache_write_input_tokens': 0, 'output_tokens': 30},
                    'last_token_usage': {'input_tokens': 100, 'cached_input_tokens': 20,
                                         'cache_write_input_tokens': 0, 'output_tokens': 30}}}, '2026-10-01T00:00:04Z'),
                event('event_msg', {'type': 'task_complete', 'turn_id': 'turn-1'}, '2026-10-01T00:00:05Z'),
            ]
            log.write_text(''.join(first), encoding='utf-8')
            original = GlobalMonitor(root=root, cache_path=cache)
            result = original.poll()
            self.assertFalse(result['loading'])
            self.assertEqual(result['tasks'][0]['usage']['session']['gpt-6-sol']['input_tokens'], 100)
            self.assertTrue(cache.exists())
            self.assertNotIn('PRIVATE TEST MESSAGE', cache.read_text(encoding='utf-8'))

            restored = GlobalMonitor(root=root, cache_path=cache)
            result = restored.poll()
            self.assertEqual(restored.readers[log].offset, log.stat().st_size)
            self.assertEqual(result['tasks'][0]['usage']['session']['gpt-6-sol']['input_tokens'], 100)
            with log.open('a', encoding='utf-8') as stream:
                stream.write(event('event_msg', {'type': 'token_count', 'info': {
                    'total_token_usage': {'input_tokens': 150, 'cached_input_tokens': 30,
                                          'cache_write_input_tokens': 0, 'output_tokens': 40},
                    'last_token_usage': {'input_tokens': 50, 'cached_input_tokens': 10,
                                         'cache_write_input_tokens': 0, 'output_tokens': 10}}}, '2026-10-01T00:00:06Z'))
            result = restored.poll()
            self.assertEqual(result['tasks'][0]['usage']['session']['gpt-6-sol']['input_tokens'], 150)
            restored.next_cache_save = 0
            restored.poll()
            third = GlobalMonitor(root=root, cache_path=cache)
            self.assertEqual(third.poll()['tasks'][0]['usage']['session']['gpt-6-sol']['input_tokens'], 150)

    def test_partial_price_and_compact_money(self):
        bucket = {'priced': {'input_tokens': 1_000_000, 'cached_input_tokens': 0,
                             'cache_write_input_tokens': 0, 'output_tokens': 0},
                  'unknown': {'input_tokens': 1, 'cached_input_tokens': 0,
                              'cache_write_input_tokens': 0, 'output_tokens': 0}}
        result = summarize(bucket, {'priced': {'input': 2, 'cached': 0, 'output': 0}})
        self.assertEqual(result['cost_usd'], 2)
        self.assertEqual(result['unpriced'], ['unknown'])
        self.assertEqual(money(1234567), '≈ $1.23M')

    def test_theme_uses_sprite_colour_and_readable_text(self):
        image = QImage(100, 100, QImage.Format_ARGB32)
        image.fill(QColor('#326da8'))
        background = theme_from_image(image)
        self.assertGreater(background.blue(), background.red())
        self.assertIn(contrast_text(background), ('#ffffff', '#101820'))

    def test_session_scope_selects_one_task_while_all_scope_sums_every_task(self):
        older = {'task_id': 'older', 'active': False, 'started_at': 10, 'finished_at': 20}
        current = {'task_id': 'current', 'active': True, 'started_at': 30, 'finished_at': None}
        owner = SimpleNamespace(settings={'monitor_thread_id': None},
                                latest_status={'tasks': [older, current]})
        self.assertEqual(scope_tasks(owner, 'session')[0], [current])
        self.assertEqual(scope_tasks(owner, 'all')[0], [older, current])
        owner.settings['monitor_thread_id'] = 'older'
        self.assertEqual(scope_tasks(owner, 'session')[0], [older])
        self.assertEqual(scope_tasks(owner, 'all')[0], [older, current])


if __name__ == '__main__':
    unittest.main()
