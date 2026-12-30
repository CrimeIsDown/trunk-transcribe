import unittest
from unittest.mock import MagicMock, patch

from app import worker
from app.core.transcription_profiles import build_pool_profile, build_vendor_profile


def build_metadata(audio_type: str = "analog") -> dict:
    return {
        "freq": 1,
        "start_time": 1700000000,
        "stop_time": 1700000005,
        "call_length": 5.0,
        "talkgroup": 1,
        "talkgroup_tag": "tag",
        "talkgroup_description": "desc",
        "talkgroup_group_tag": "group-tag",
        "talkgroup_group": "group",
        "audio_type": audio_type,
        "short_name": "short",
        "emergency": 0,
        "encrypted": 0,
        "freqList": [],
        "srcList": [],
    }


class TestWorkerRouting(unittest.TestCase):
    def tearDown(self):
        worker.search_adapters = []

    def test_get_transcription_queue_defaults_to_local_whisper_pool(self):
        with patch.dict("os.environ", {}, clear=True):
            self.assertEqual(
                "transcribe.model.whisper-large-v3",
                worker.get_transcription_queue(),
            )

    def test_get_transcription_queue_routes_vendor_profiles(self):
        self.assertEqual(
            "transcribe.model.whisper-1",
            worker.get_transcription_queue(
                build_vendor_profile("openai", "whisper-1", "whisper-1")
            ),
        )

    def test_get_transcription_queue_routes_pool_profiles(self):
        self.assertEqual(
            "transcribe.model.whisper-large-v3",
            worker.get_transcription_queue(
                build_pool_profile(
                    platform="vast",
                    family="whisper",
                    variant="large-v3",
                    provider="speaches",
                    model="Systran/faster-whisper-large-v3",
                    model_key="whisper-large-v3",
                )
            ),
        )

    def test_queue_task_routes_to_profile_queue_and_post_queue(self):
        transcribe_signature = MagicMock()
        transcribe_signature.set.return_value = transcribe_signature
        post_signature = MagicMock()
        post_signature.set.return_value = post_signature
        chain_result = MagicMock()
        chain_result.apply_async.return_value = "queued"
        transcribe_signature.__or__.return_value = chain_result

        options = {
            "initial_prompt": "",
            "cleanup": False,
            "vad_filter": False,
            "decode_options": {},
            "cleanup_config": [],
        }
        profile = build_pool_profile(
            platform="vast",
            family="whisper",
            variant="large-v3",
            provider="speaches",
            model="Systran/faster-whisper-large-v3",
            model_key="whisper-large-v3",
        )

        with patch("app.worker.transcribe_task.s", return_value=transcribe_signature):
            with patch(
                "app.worker.post_transcribe_task.s", return_value=post_signature
            ):
                result = worker.queue_task(
                    "https://example.com/audio.wav",
                    {"audio_type": "analog"},
                    options,
                    transcription_profile=profile,
                )

        self.assertEqual("queued", result)
        transcribe_signature.set.assert_called_once_with(
            queue="transcribe.model.whisper-large-v3"
        )
        post_signature.set.assert_called_once_with(queue="post_transcribe")
        chain_result.apply_async.assert_called_once_with()

    def test_queue_task_routes_vendor_jobs_to_vendor_queue(self):
        transcribe_signature = MagicMock()
        transcribe_signature.set.return_value = transcribe_signature
        post_signature = MagicMock()
        post_signature.set.return_value = post_signature
        chain_result = MagicMock()
        chain_result.apply_async.return_value = "queued"
        transcribe_signature.__or__.return_value = chain_result

        options = {
            "initial_prompt": "",
            "cleanup": False,
            "vad_filter": False,
            "decode_options": {},
            "cleanup_config": [],
        }

        with patch("app.worker.transcribe_task.s", return_value=transcribe_signature):
            with patch(
                "app.worker.post_transcribe_task.s", return_value=post_signature
            ):
                result = worker.queue_task(
                    "https://example.com/audio.wav",
                    {"audio_type": "analog"},
                    options,
                    transcription_profile=build_vendor_profile(
                        "deepinfra",
                        "openai/whisper-large-v3-turbo",
                        "whisper-large-v3-turbo",
                    ),
                )

        self.assertEqual("queued", result)
        transcribe_signature.set.assert_called_once_with(
            queue="transcribe.model.whisper-large-v3-turbo"
        )
        post_signature.set.assert_called_once_with(queue="post_transcribe")
        chain_result.apply_async.assert_called_once_with()

    def test_post_transcribe_task_patches_and_indexes_enriched_metadata(self):
        search_adapter = MagicMock()
        search_adapter.index_call.return_value = "https://search.example/call"
        worker.search_adapters = [search_adapter]

        result = {
            "result": {
                "text": "hello world",
                "segments": [{"start": 0.0, "end": 1.0, "text": "hello world"}],
                "language": "en",
            },
            "transcription_provider": "openai",
            "transcription_model": "whisper-1",
        }
        metadata = build_metadata()
        geo = {"geo": {"lat": 1.0, "lng": 2.0}, "geo_formatted_address": "123 Main"}

        with patch("app.worker.api_client.call") as api_call_mock:
            with patch("app.geocoding.geocoding.lookup_geo", return_value=geo):
                with patch("app.notifications.notification.send_notifications"):
                    transcript_text = worker.post_transcribe_task.run(
                        result,
                        metadata,
                        "https://example.com/audio.wav",
                        id=42,
                    )

        self.assertEqual("hello world", transcript_text)
        api_call_mock.assert_called_once()
        self.assertEqual("patch", api_call_mock.call_args.args[0])
        self.assertEqual("calls/42", api_call_mock.call_args.args[1])
        self.assertEqual(
            "openai",
            api_call_mock.call_args.kwargs["json"]["raw_metadata"][
                "transcription_provider"
            ],
        )
        self.assertEqual(
            "whisper-1",
            api_call_mock.call_args.kwargs["json"]["raw_metadata"][
                "transcription_model"
            ],
        )
        indexed_metadata = search_adapter.index_call.call_args.args[1]
        self.assertEqual("openai", indexed_metadata["transcription_provider"])
        self.assertEqual("whisper-1", indexed_metadata["transcription_model"])

    def test_map_points_never_trigger_alerts_or_replace_provider_points(self):
        search = MagicMock()
        worker.search_adapters = [search]
        result = {
            "text": "At Ontario and State",
            "language": "en",
            "segments": [{"start": 0.0, "end": 1.0, "text": "At Ontario and State"}],
        }
        candidate = {
            "geo": {"lat": 41.89, "lng": -87.63},
            "geo_formatted_address": "ONTARIO ST & STATE ST, Chicago, IL",
        }
        for provider in (
            None,
            {"geo": {"lat": 41.8, "lng": -87.6}, "geo_formatted_address": "provider"},
        ):
            with (
                patch("app.worker.api_client.call") as api,
                patch("app.geocoding.geocoding.lookup_geo", return_value=provider),
                patch(
                    "app.geocoding.local_map.lookup_map_geo", return_value=candidate
                ) as local,
                patch("app.notifications.notification.send_notifications") as notify,
            ):
                worker.post_transcribe_task.run(
                    result, build_metadata(), "https://example.invalid/clip", id=7
                )
            self.assertEqual(api.call_args.kwargs["json"]["geo"], provider or candidate)
            self.assertEqual(search.index_call.call_args.args[4], provider or candidate)
            self.assertEqual(notify.call_args.args[3], provider)
            self.assertEqual(local.call_count, int(provider is None))


if __name__ == "__main__":
    unittest.main()
