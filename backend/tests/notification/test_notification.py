import json
import os
import platform
from apprise import NotifyFormat
import pytz
import time
import unittest

from datetime import datetime
from urllib.parse import parse_qs, urlsplit
from unittest.mock import patch, Mock, ANY

from app.models.metadata import Metadata
from app.notifications.config import AlertConfig
from app.notifications import notification


class TestTruncateTranscript(unittest.TestCase):
    def test_truncate_max_length_transcript(self):
        transcript = "A" * 824
        result = notification.truncate_transcript(transcript)
        self.assertEqual(result, transcript)

    def test_truncates_over_max_length_transcript(self):
        # max is 1024 - 200 = 824 chars; build one longer
        transcript = "B" * 825
        result = notification.truncate_transcript(transcript)
        self.assertTrue(result.endswith("... (truncated)"))
        # The result begins with the first 824 Bs (the truncated portion)
        self.assertTrue(result.startswith("B" * 824))

    def test_short_transcript_unchanged(self):
        transcript = "short"
        self.assertEqual(transcript, notification.truncate_transcript(transcript))


class AppriseStub:
    def __init__(self):
        self.channels = []

    def add(self, channel):
        self.channels.append(channel)


class TestAddChannels(unittest.TestCase):
    def test_add_channels_with_token(self):
        apprise = AppriseStub()
        channels = ["tgram://$TELEGRAM_BOT_TOKEN"]
        os.environ["TELEGRAM_BOT_TOKEN"] = "no-token-defined"
        result = notification.add_channels(apprise, channels)

        self.assertEqual(len(result.channels), 1)
        self.assertIn("tgram://no-token-defined", result.channels)


class TestBuildSuffix(unittest.TestCase):
    def test_build_suffix_with_all_additional_info(self):
        delayed_threshold = 120  # seconds
        now = datetime.now()
        metadata = {
            "talkgroup_tag": "TG123",
            "stop_time": now.timestamp() - delayed_threshold - 1,
            "start_time": time.time(),
        }
        search_url = "https://example.com/search?q=TG123"
        result = notification.build_suffix(
            metadata, add_talkgroup=True, search_url=search_url
        )

        linux_format = "%-m/%-d/%Y %-I:%M:%S %p %Z"
        windows_format = linux_format.replace("-", "#")
        timestamp = (
            datetime.fromtimestamp(metadata["start_time"], tz=pytz.UTC)
            .astimezone(pytz.timezone(os.getenv("DISPLAY_TZ", "America/Chicago")))
            .strftime(
                windows_format if platform.system() == "Windows" else linux_format
            )
        )
        expected_suffix = (
            f"<b>{metadata['talkgroup_tag']}</b><br /><br /><i>{timestamp} (delayed)</i>"
            f'<br /><br /><a href="{search_url}">View in search</a>'
        )
        self.assertEqual(result, expected_suffix)


class TestCheckTranscriptForAlertKeywords(unittest.TestCase):
    def test_check_transcript_for_alert_keywords(self):
        transcript = """
            This is a test transcript.
            It contains keywords like fire, shoot, and crime.
            The keywords should be matched regardless of case.
            Another line with FIRE.
            A line without any matching keyword.
        """
        keywords = ["fire", "shoot", "crime", "line with FIRE"]
        expected_matched_keywords = ["fire", "line with FIRE"]
        expected_matched_lines = [
            "It contains keywords like fire, shoot, and crime.",
            "Another line with FIRE.",
        ]

        matched_keywords, matched_lines = (
            notification.check_transcript_for_alert_keywords(transcript, keywords)
        )

        self.assertTrue(set(expected_matched_keywords).issubset(set(matched_keywords)))
        self.assertListEqual(
            [line.strip() for line in matched_lines], expected_matched_lines
        )


class TestGetMatchingConfig(unittest.TestCase):
    def test_get_matching_config(self):
        metadata = Metadata(talkgroup="TG123", short_name="ShortName123")
        config = {
            r"TG.*@.*": {"config1": "value1"},
            r"TG\d+@ShortName\d+": {"config2": "value2"},
            r"OtherRegex": {"config3": "value3"},
        }
        expected_matching_configs = [{"config1": "value1"}, {"config2": "value2"}]
        matching_configs = notification.get_matching_config(metadata, config)
        self.assertListEqual(matching_configs, expected_matching_configs)


class TestSendNotifications(unittest.TestCase):
    @patch("app.notifications.notification.AppriseAttachment")
    @patch("app.notifications.notification.Apprise")
    @patch("app.notifications.notification.get_notifications_config")
    def test_keyword_email_research_link(self, get_config, apprise, attachment):
        metadata = {
            "talkgroup": 1,
            "short_name": "test",
            "talkgroup_tag": "Zone 1 & 2",
            "start_time": 1735689600,
            "stop_time": 1735689610,
        }
        source = "https://crimeisdown.com/transcripts/search?index=fixture#hit-1"
        alert = {"channels": ["ses://fixture"], "keywords": ["match"]}
        get_config.return_value = {".*": {"channels": [], "alerts": [alert]}}

        def render(url):
            with patch.object(notification, "time", return_value=1735689611):
                notification.send_notifications(
                    "fixture.wav", metadata, Mock(html="match details"), None, url
                )
            return apprise.return_value.notify.call_args.kwargs

        message = render(source)
        attachment.assert_called_once_with("fixture.wav")
        self.assertIs(message["attach"], attachment.return_value)
        self.assertIn(f'<a href="{source}">View in search</a>', message["body"])
        self.assertIn("match details", message["body"])
        self.assertIn("Investigate radio traffic in Sirens", message["body"])
        link = urlsplit(message["body"].split('href="')[-1].split('"')[0])
        self.assertEqual(link._replace(fragment="").geturl(), "https://sirens.app/")
        self.assertEqual(
            parse_qs(link.fragment),
            {
                "prompt": [
                    "What radio traffic was reported on Zone 1 & 2 around 2025-01-01 00:00:00 UTC? Include times and sources."
                ]
            },
        )

        for url in ("", "https://example.org/transcripts/search"):
            self.assertNotIn("sirens.app", render(url)["body"])
        with patch.dict(metadata, start_time=None):
            self.assertNotIn("sirens.app", render(source)["body"])
        with patch.dict(metadata, talkgroup_tag=""):
            self.assertNotIn("sirens.app", render(source)["body"])
        alert["channels"].append("tgram://fixture")
        self.assertNotIn("sirens.app", render(source)["body"])

    @patch("app.notifications.notification.get_notifications_config")
    @patch("app.models.transcript.Transcript")
    def test_send_notifications(self, mock_transcript, mock_get_notifications_config):
        audio_file = "audio.wav"
        search_url = "https://example.com/search?q=TG123"

        with open("tests/data/11-1673118186_460378000-call_0.json", "rb") as call_json:
            metadata = json.load(call_json)

        mock_transcript_instance = mock_transcript.return_value
        mock_transcript_instance.html = "<p>This is the transcript.</p>"

        mock_get_notifications_config.return_value = {
            "regex1": {
                "config_key1": "config_value1",
                "config_key2": "config_value2",
                "alerts": [],
            },
            "regex2": {
                "config_key3": "config_value3",
                "config_key4": "config_value4",
                "alerts": [],
            },
        }

        notification.send_notifications(
            audio_file, metadata, mock_transcript_instance, None, search_url
        )


class TestNotify(unittest.TestCase):
    @patch("app.notifications.notification.build_suffix")
    @patch("app.notifications.notification.truncate_transcript")
    @patch("app.notifications.notification.add_channels")
    def test_notify_channels(
        self,
        mock_add_channels,
        mock_truncate_transcript,
        mock_build_suffix,
    ):
        # Mock input data
        config = {
            "channels": ["tgram://channel1", "tgram://channel2"],
            "append_talkgroup": True,
        }
        audio_file = "audio.wav"
        metadata = {"talkgroup_tag": "TG123"}
        transcript = "This is the transcript."

        # Mock return values and behaviors
        mock_truncate_transcript.return_value = transcript
        mock_build_suffix.return_value = "TG123"

        # Mock the Apprise instance
        apprise_mock = Mock()
        mock_add_channels.return_value = apprise_mock

        # Call the function
        notification.notify(config, metadata, transcript, audio_file)

        # Perform assertions
        mock_truncate_transcript.assert_called_once_with(transcript)
        mock_build_suffix.assert_called_once_with(metadata, True, "")
        apprise_mock.notify.assert_called_once_with(
            body="<br />".join([transcript, "TG123"]),
            body_format=NotifyFormat.HTML,
            title="",
            attach=ANY,
        )

    @patch("app.notifications.notification.build_suffix")
    @patch("app.notifications.notification.truncate_transcript")
    @patch("app.notifications.notification.add_channels")
    def test_send_alert(
        self, mock_add_channels, mock_truncate_transcript, mock_build_suffix
    ):
        # Mock input data
        config = AlertConfig(
            {
                "channels": ["tgram://channel1", "tgram://channel2"],
                "keywords": ["keyword1", "keyword2"],
            }
        )
        metadata = {"talkgroup_tag": "TG123"}
        transcript = "This is the transcript."
        mp3_file = "audio.mp3"
        search_url = "https://example.com"

        # Mock return values and behaviors
        mock_truncate_transcript.return_value = transcript
        mock_build_suffix.return_value = "TG123"

        # Mock the Apprise instance
        apprise_mock = Mock()
        mock_add_channels.return_value = apprise_mock

        # Call the function
        notification.notify(config, metadata, transcript, mp3_file, "", search_url)

        # Perform assertions
        mock_truncate_transcript.assert_called_once_with(transcript)
        mock_build_suffix.assert_called_once_with(metadata, True, search_url)
        apprise_mock.notify.assert_called_once()


class TestNotification(unittest.TestCase):
    def test_alerts_when_keyword_and_traveltime_match(self):
        config = {
            "channels": [
                "tgram://$TELEGRAM_BOT_TOKEN/-1",
            ],
            "keywords": ["96"],
            "location": {
                "geo": {"lat": 41.872321, "lng": -87.764948},
                "travel_time": 1800,
            },
        }
        transcript = "E96: Engine company 96 in the truck 333 north central"
        geo = {
            "geo": {"lat": 41.886719, "lng": -87.764503},
            "geo_formatted_address": "333 N Central Ave, Chicago, IL 60644",
        }

        should_send, title, body = notification.should_send_alert(
            config, transcript, geo
        )

        self.assertTrue(should_send)
        self.assertRegex(
            title,
            r"96 detected in transcript Location 333 N Central Ave, Chicago, IL 60644 \(under ([0-9]+) minutes away\) detected in transcript",
        )
        self.assertEqual(transcript, body)

    def test_does_not_alert_when_keyword_and_traveltime_do_not_match(self):
        config = {
            "channels": [
                "tgram://$TELEGRAM_BOT_TOKEN/-1",
            ],
            "keywords": ["abc"],
            "location": {
                "geo": {"lat": 41.872321, "lng": -87.764948},
                "travel_time": 60,
            },
        }
        transcript = "E96: Engine company 96 in the truck 333 north central"
        geo = {
            "geo": {"lat": 41.886719, "lng": -87.764503},
            "geo_formatted_address": "333 N Central Ave, Chicago, IL 60644",
        }

        should_send, title, body = notification.should_send_alert(
            config, transcript, geo
        )

        self.assertFalse(should_send)
        self.assertEqual(title, "")
        self.assertEqual(body, transcript)

    def test_does_not_alert_when_keyword_does_not_match(self):
        config = {
            "channels": [
                "tgram://$TELEGRAM_BOT_TOKEN/-1",
            ],
            "keywords": ["abc"],
        }
        transcript = "E96: Engine company 96 in the truck 333 north central"
        geo = {
            "geo": {"lat": 41.886719, "lng": -87.764503},
            "geo_formatted_address": "333 N Central Ave, Chicago, IL 60644",
        }

        should_send, title, body = notification.should_send_alert(
            config, transcript, geo
        )

        self.assertFalse(should_send)
        self.assertEqual(title, "")
        self.assertEqual(body, transcript)

    def test_does_not_alert_when_no_location(self):
        config = {
            "channels": [
                "tgram://$TELEGRAM_BOT_TOKEN/-1",
            ],
            "location": {
                "geo": {"lat": 41.872321, "lng": -87.764948},
                "travel_time": 1,
            },
        }
        transcript = "blah"
        geo = None

        should_send, title, body = notification.should_send_alert(
            config, transcript, geo
        )

        self.assertFalse(should_send)
        self.assertEqual(title, "")
        self.assertEqual(body, transcript)


class TestBuildSuffixEdgeCases(unittest.TestCase):
    def test_build_suffix_no_talkgroup_no_delay_no_url(self):
        # Recent call (not delayed), no talkgroup, no URL - suffix should be empty
        metadata = {
            "talkgroup_tag": "TG123",
            "stop_time": time.time(),  # just happened, not delayed
            "start_time": time.time(),
        }
        result = notification.build_suffix(metadata, add_talkgroup=False, search_url="")
        self.assertEqual("", result)

    def test_build_suffix_only_talkgroup(self):
        metadata = {
            "talkgroup_tag": "TG456",
            "stop_time": time.time(),
            "start_time": time.time(),
        }
        result = notification.build_suffix(metadata, add_talkgroup=True, search_url="")
        self.assertIn("<b>TG456</b>", result)
        self.assertNotIn("(delayed)", result)
        self.assertNotIn("View in search", result)

    def test_build_suffix_only_url(self):
        metadata = {
            "talkgroup_tag": "TG789",
            "stop_time": time.time(),
            "start_time": time.time(),
        }
        search_url = "https://example.com/search"
        result = notification.build_suffix(
            metadata, add_talkgroup=False, search_url=search_url
        )
        self.assertIn("View in search", result)
        self.assertIn(search_url, result)
        self.assertNotIn("<b>", result)


class TestShouldSendAlertRadius(unittest.TestCase):
    def test_alerts_when_location_within_radius(self):
        config = {
            "channels": ["tgram://$TELEGRAM_BOT_TOKEN/-1"],
            "location": {
                "geo": {"lat": 41.872321, "lng": -87.764948},
                "radius": 5,  # 5 miles - nearby incident should match
            },
        }
        # Incident very close to user (< 5 miles)
        geo = {
            "geo": {"lat": 41.886719, "lng": -87.764503},
            "geo_formatted_address": "333 N Central Ave, Chicago, IL 60644",
        }
        transcript = "fire at 333 north central"

        should_send, title, body = notification.should_send_alert(
            config, transcript, geo
        )

        self.assertTrue(should_send)
        self.assertIn("333 N Central Ave", title)

    def test_does_not_alert_when_location_outside_radius(self):
        config = {
            "channels": ["tgram://$TELEGRAM_BOT_TOKEN/-1"],
            "location": {
                "geo": {"lat": 41.872321, "lng": -87.764948},
                "radius": 0.01,  # 0.01 miles - extremely tight radius
            },
        }
        # Incident across town (much more than 0.01 miles)
        geo = {
            "geo": {"lat": 41.999, "lng": -87.900},
            "geo_formatted_address": "Far Away, Chicago, IL",
        }
        transcript = "incident at far away location"

        should_send, title, body = notification.should_send_alert(
            config, transcript, geo
        )

        self.assertFalse(should_send)


class TestShouldSendAlertIgnoreKeywords(unittest.TestCase):
    def test_does_not_alert_when_ignore_keyword_present(self):
        config = {
            "channels": ["tgram://$TELEGRAM_BOT_TOKEN/-1"],
            "keywords": ["fire"],
            "ignore_keywords": ["test"],
        }
        # "fire" matches but "test" is also present → should be suppressed
        transcript = "this is a test fire alarm"
        geo = None

        should_send, title, body = notification.should_send_alert(
            config, transcript, geo
        )

        self.assertFalse(should_send)

    def test_alerts_when_keyword_matches_and_no_ignore_keyword(self):
        config = {
            "channels": ["tgram://$TELEGRAM_BOT_TOKEN/-1"],
            "keywords": ["fire"],
            "ignore_keywords": ["test"],
        }
        transcript = "active fire at the warehouse"
        geo = None

        should_send, title, body = notification.should_send_alert(
            config, transcript, geo
        )

        self.assertTrue(should_send)
        self.assertIn("fire", title)

    def test_alerts_when_ignore_keywords_is_empty_list(self):
        config = {
            "channels": ["tgram://$TELEGRAM_BOT_TOKEN/-1"],
            "keywords": ["fire"],
            "ignore_keywords": [],
        }
        transcript = "active fire reported"
        geo = None

        should_send, title, body = notification.should_send_alert(
            config, transcript, geo
        )

        self.assertTrue(should_send)


if __name__ == "__main__":
    unittest.main()
