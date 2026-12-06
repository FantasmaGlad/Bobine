"""Description d'une vidéo transmise aux moteurs de lecture."""


from app.paths.names import file_name


def video_details(video) -> dict:
    return {
        "release": video.release,
        "thumbnail_url": file_name(video.thumbnail_path),
        "description": video.description,
        "audio_channels": video.audio_channels,
        "audio_codec": video.audio_codec,
        "fps": video.fps,
        "bitrate_kbps": video.bitrate_kbps,
        "width": video.width,
        "height": video.height,
    }


def video_item(video) -> dict:
    return {
        "id": video.id,
        "title": video.title,
        "duration_seconds": video.duration_seconds,
        "program": video.program,
        "storage_id": video.storage_id,
        **video_details(video),
    }


def playlist_video_items(playlist) -> list[dict]:
    return [video_item(item.video) for item in sorted(playlist.items, key=lambda item: item.position) if item.video.available]
