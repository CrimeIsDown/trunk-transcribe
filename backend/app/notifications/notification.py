import logging
import os
import re
from datetime import datetime
from sys import platform
import sys
from time import time
from typing import Tuple
from urllib.parse import urlencode

import pytz
from apprise import Apprise, AppriseAttachment, NotifyFormat
from geopy import distance, point

from app.geocoding import geocoding, routing
from .config import (
    AlertConfig,
    NotificationConfig,
    get_notifications_config,
)
from app.models.metadata import Metadata
from app.models.transcript import Transcript
from app.utils.cache import get_ttl_hash


# TODO: write tests
def truncate_transcript(transcript: str) -> str:
    # Telegram has a 1024 char max for the caption, so truncate long ones
    # (we use less than 1024 to account for long URLs and what we will add next)
    transcript_max_len = 1024 - 200
    if len(transcript) > transcript_max_len:
        transcript = f"{transcript[:transcript_max_len]}... (truncated)"
    return transcript


def add_channels(apprise: Apprise, channels: list) -> Apprise:  # pragma: no cover
    for channel in channels:
        if channel.startswith("tgram://"):
            channel = channel.replace(
                "$TELEGRAM_BOT_TOKEN",
                os.getenv("TELEGRAM_BOT_TOKEN", "no-token-defined"),
            )

        logging.debug("Adding channel: " + channel)
        apprise.add(channel)
    return apprise


# TODO: write tests
def build_suffix(
    metadata: Metadata, add_talkgroup: bool = False, search_url: str = ""
) -> str:
    suffix = []
    if add_talkgroup:
        suffix.append(f"<b>{metadata['talkgroup_tag']}</b>")

    # If delayed by over DELAYED_CALL_THRESHOLD add delay warning
    if time() - metadata["stop_time"] > float(os.getenv("DELAYED_CALL_THRESHOLD", 120)):
        linux_format = "%-m/%-d/%Y %-I:%M:%S %p %Z"
        windows_format = linux_format.replace("-", "#")
        timestamp = (
            datetime.fromtimestamp(metadata["start_time"], tz=pytz.UTC)
            .astimezone(pytz.timezone(os.getenv("DISPLAY_TZ", "America/Chicago")))
            .strftime(windows_format if platform == "win32" else linux_format)
        )
        suffix.append(f"<br /><i>{timestamp} (delayed)</i>")

    if len(search_url):
        suffix.append(f'<br /><a href="{search_url}">View in search</a>')

    return "<br />".join(suffix)


# TODO: write tests
def check_transcript_for_alert_keywords(
    transcript: str, keywords: list[str]
) -> tuple[list[str], list[str]]:
    matched_keywords = []
    matched_lines = []
    for line in transcript.splitlines():
        matches = [
            keyword
            for keyword in keywords
            if re.compile(rf"\b{keyword}\b", re.IGNORECASE).search(line)
        ]
        if len(matches):
            matched_keywords += matches
            matched_lines.append(line)
    return list(set(matched_keywords)), matched_lines


# TODO: write tests
def get_matching_config(
    metadata: Metadata, config: dict[str, NotificationConfig]
) -> list[NotificationConfig]:
    return [
        c
        for regex, c in config.items()
        if re.compile(regex).search(f"{metadata['talkgroup']}@{metadata['short_name']}")
    ]


def send_notifications(
    raw_audio_url: str,
    metadata: Metadata,
    transcript: Transcript,
    geo: geocoding.GeoResponse | None,
    search_url: str,
) -> None:  # pragma: no cover
    # If delayed over our MAX_CALL_AGE, don't bother sending to Telegram
    max_age = float(os.getenv("MAX_CALL_AGE", 1200))
    if max_age > 0 and time() - metadata["stop_time"] > max_age:
        logging.debug("Not sending notifications since call is too old")
        return

    config = get_notifications_config(get_ttl_hash(cache_seconds=60))

    transcript_html = transcript.html

    for match in get_matching_config(metadata, config):
        if len(match["channels"]):
            logging.debug(
                f"Detected match for {metadata}, sending call to {match['channels']}"
            )
            notify(match, metadata, transcript_html, raw_audio_url)
        for alert_config in match["alerts"]:
            if len(alert_config["channels"]):
                should_send, title, body = should_send_alert(
                    alert_config, transcript_html, geo
                )
                if should_send:
                    logging.debug(
                        f"Detected match for {metadata}, sending alert for config {alert_config} with title {title}"
                    )
                    notify(
                        alert_config, metadata, body, raw_audio_url, title, search_url
                    )


def sirens_link(metadata: Metadata) -> str:
    # Only public channel and time belong in the editable draft.
    channel = (metadata.get("talkgroup_tag") or "").strip()
    if not channel or len(channel) > 100 or not channel.isprintable():
        return ""
    try:
        timestamp = datetime.fromtimestamp(metadata["start_time"], tz=pytz.UTC)
    except (KeyError, TypeError, ValueError, OverflowError, OSError):
        return ""
    prompt = (
        f"What radio traffic was reported on {channel} around "
        f"{timestamp:%Y-%m-%d %H:%M:%S} UTC? Include times and sources."
    )
    url = "https://sirens.app/#" + urlencode({"prompt": prompt})
    return f'<br /><a href="{url}">Investigate radio traffic in Sirens</a>'


def notify(
    config: NotificationConfig | AlertConfig,
    metadata: Metadata,
    body: str,
    audio_file: str,
    title: str = "",
    search_url: str = "",
) -> None:  # pragma: no cover
    # Captions are only 1024 chars max so we must truncate the transcript to fit for Telegram
    if "tgram://" in str(config["channels"]):
        body = truncate_transcript(body)

    should_add_talkgroup = (
        config["append_talkgroup"] if "append_talkgroup" in config else True
    )
    suffix = build_suffix(metadata, should_add_talkgroup, search_url)

    # Apprise shares one body across destinations. Keep capped channels unchanged.
    if (
        config.get("keywords")
        and search_url.partition("?")[0].rstrip("/")
        == "https://crimeisdown.com/transcripts/search"
        and all(
            channel.startswith(("ses://", "mailgun://"))
            for channel in config["channels"]
        )
    ):
        suffix += sirens_link(metadata)

    add_channels(Apprise(), config["channels"]).notify(
        body="<br />".join([body, suffix]),
        body_format=NotifyFormat.HTML,
        title=title,
        attach=AppriseAttachment(audio_file),
    )


def should_send_alert(
    config: AlertConfig, transcript: str, geo: geocoding.GeoResponse | None
) -> Tuple[bool, str, str]:
    """
    Notification options:
    - keyword
    - location / radius
    - location / travel time
    - LLM based (TBA)
    """

    condition_results = []
    title = ""
    body = transcript

    keywords = config.get("keywords")
    if keywords:
        matched_keywords, matched_lines = check_transcript_for_alert_keywords(
            transcript, keywords
        )
        ignore_keywords = config.get("ignore_keywords")
        if ignore_keywords:
            matched_ignore_keywords, _ = check_transcript_for_alert_keywords(
                transcript, ignore_keywords
            )
        else:
            matched_ignore_keywords = []

        match = len(matched_keywords) > 0 and len(matched_ignore_keywords) == 0
        condition_results.append(match)
        if match:
            title = (
                title + " " + ", ".join(matched_keywords) + " detected in transcript"
            )

            # Avoid duplicating the transcript if we don't have to
            transcript_excerpt = "<br />".join(matched_lines)
            if transcript_excerpt != transcript:
                body = transcript_excerpt + "<br />&#8213;&#8213;&#8213;<br />" + body

    location = config.get("location")
    if location and geo:
        incident_location = point.Point(geo["geo"]["lat"], geo["geo"]["lng"])
        user_location = point.Point(location["geo"]["lat"], location["geo"]["lng"])

        if max_radius := location.get("radius"):
            distance_to_incident = distance.distance(
                user_location, incident_location
            ).miles
            match = distance_to_incident < float(max_radius)
            logging.debug(
                f"Compared distance to incident {distance_to_incident} with max radius {max_radius}, got {match}"
            )
            condition_results.append(match)
            if match:
                title = (
                    title
                    + f" Location {geo['geo_formatted_address']} ({distance_to_incident:.2f} miles away) detected in transcript"
                )

        if travel_time_max := location.get("travel_time"):
            travel_time_max = int(travel_time_max)
            approximate_duration = True
            if os.getenv("TRAVEL_TIME_CALCULATION_METHOD") == "directions":
                duration = routing.calculate_route_duration_via_directions(
                    user_location, incident_location
                )
                approximate_duration = False
            elif travel_time_max > 60 and travel_time_max <= 60 * 60:
                duration = routing.calculate_route_duration_via_isochrone(
                    user_location, incident_location, travel_time_max
                )
            else:
                duration = sys.maxsize
            match = duration < travel_time_max
            logging.debug(
                f"Compared travel time to incident {duration}s with max travel time {travel_time_max}s, got {match}"
            )
            condition_results.append(match)
            if match:
                duration_min = duration / 60
                if approximate_duration:
                    title = (
                        title
                        + f" Location {geo['geo_formatted_address']} (under {duration_min:.0f} minutes away) detected in transcript"
                    )
                else:
                    title = (
                        title
                        + f" Location {geo['geo_formatted_address']} ({duration_min:.0f} minutes away) detected in transcript"
                    )

    # if config.get("custom_gpt_prompt"):
    # TODO: send the prompt and transcript to the LLM to determine if we should notify

    behavior = "AND"
    should_send = (
        len(condition_results) > 0
        and condition_results.count(True) == len(condition_results)
        if behavior == "AND"
        else True in condition_results
    )

    return should_send, title.strip(), body.strip()
