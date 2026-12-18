import unittest
from io import BytesIO
from unittest.mock import patch
from urllib.error import URLError

from build_feed import fetch, main, mirror


def feed(guid='old', url='https://example.org/old.mp3', extra=''):
    return f'<rss><channel><title>DC TV with Lee Heggan</title><item><guid>{guid}</guid><pubDate>date</pubDate><enclosure url="{url}" length="123" type="audio/mpeg"/></item>{extra}</channel></rss>'.encode()


class MirrorTests(unittest.TestCase):
    def test_fetch_retries_transient_errors_without_changing_the_feed(self):
        with patch('build_feed.urlopen', side_effect=[URLError('timeout'), URLError('timeout'),
                                                      BytesIO(b'<rss/>')]) as opener, \
                patch('build_feed.time.sleep') as sleep:
            self.assertEqual(fetch(), b'<rss/>')
        self.assertEqual(opener.call_count, 3)
        self.assertEqual([call.args[0] for call in sleep.call_args_list], [5, 10])

    def test_fetch_stops_after_three_failed_attempts(self):
        with patch('build_feed.urlopen', side_effect=URLError('timeout')) as opener, \
                patch('build_feed.time.sleep') as sleep:
            with self.assertRaises(URLError):
                fetch()
        self.assertEqual(opener.call_count, 3)
        self.assertEqual(sleep.call_count, 2)

    def test_source_outage_retains_the_current_feed_without_a_failed_run(self):
        with patch('build_feed.fetch', side_effect=URLError('timeout')), \
                patch('build_feed.Path.read_bytes') as read:
            self.assertIsNone(main())
        read.assert_not_called()

    def test_preserves_existing_and_adds_new_episode(self):
        extra = '<item><guid>new</guid><pubDate>new date</pubDate><enclosure url="https://example.org/new.mp3" length="456" type="audio/mpeg"/></item>'
        self.assertIn(b'<guid>new</guid>', mirror(feed(), feed(extra=extra)))

    def test_rejects_changed_identity(self):
        with self.assertRaisesRegex(ValueError, 'identity'):
            mirror(feed(), feed(guid='replacement'))

    def test_rejects_changed_audio(self):
        with self.assertRaisesRegex(ValueError, 'audio'):
            mirror(feed(), feed(url='https://example.org/replacement.mp3'))

    def test_rejects_empty_feed(self):
        with self.assertRaisesRegex(ValueError, 'Empty'):
            mirror(feed(), b'<rss><channel/></rss>')

    def test_rejects_empty_guid(self):
        with self.assertRaisesRegex(ValueError, 'GUID'):
            mirror(feed(), feed(guid=''))


if __name__ == '__main__':
    unittest.main()
