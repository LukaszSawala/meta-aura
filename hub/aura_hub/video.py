"""Decodes one phone's HEVC stream and produces dashboard previews."""

from __future__ import annotations

import asyncio
import io
import logging
import time
from collections.abc import Awaitable, Callable

import av

log = logging.getLogger(__name__)

MAX_BACKLOG = 48  # access units (~2 s at 24 fps); beyond this we resync at the next keyframe

PreviewSink = Callable[[bytes, int, int], Awaitable[None]]  # jpeg, width, height


class VideoPipeline:
    """Every access unit must be decoded in order, so units are queued, never skipped.
    Previews are rate-limited; `latest` always holds the newest decoded frame."""

    def __init__(self, on_preview: PreviewSink, preview_fps: float = 15, jpeg_quality: int = 80) -> None:
        self.on_preview = on_preview
        self.preview_fps = preview_fps
        self.jpeg_quality = jpeg_quality
        self.latest: av.VideoFrame | None = None
        self.size: tuple[int, int] | None = None
        self.decoded = 0
        self.dropped = 0
        self.pipeline_ms: float | None = None  # unit received -> preview JPEG ready
        self._codec = av.CodecContext.create("hevc", "r")
        self._queue: asyncio.Queue[tuple[bytes, float]] = asyncio.Queue()
        self._synced = False
        self._last_preview = 0.0
        self._task = asyncio.ensure_future(self._run())

    def submit(self, access_unit: bytes, keyframe: bool) -> None:
        if self._queue.qsize() >= MAX_BACKLOG:
            self.dropped += self._queue.qsize()
            while not self._queue.empty():  # drain in place: _run is awaiting this queue object
                self._queue.get_nowait()
            self._synced = False
            log.warning("video backlog exceeded; waiting for the next keyframe")
        if not self._synced:
            if not keyframe:
                self.dropped += 1
                return
            self._synced = True
        self._queue.put_nowait((access_unit, time.monotonic()))

    def close(self) -> None:
        self._task.cancel()

    async def _run(self) -> None:
        while True:
            unit, received_at = await self._queue.get()
            try:
                frames = await asyncio.to_thread(self._decode, unit)
            except av.error.FFmpegError as exc:
                log.warning("decode error (%s); resyncing at next keyframe", exc)
                self._synced = False
                continue
            if not frames:
                continue
            self.latest = frames[-1]
            self.size = (self.latest.width, self.latest.height)
            self.decoded += len(frames)
            now = time.monotonic()
            if self.preview_fps > 0 and now - self._last_preview >= 1 / self.preview_fps:
                self._last_preview = now
                jpeg = await asyncio.to_thread(self._encode, self.latest)
                self.pipeline_ms = (time.monotonic() - received_at) * 1000
                await self.on_preview(jpeg, *self.size)

    def _decode(self, unit: bytes) -> list[av.VideoFrame]:
        return list(self._codec.decode(av.Packet(unit)))

    def _encode(self, frame: av.VideoFrame) -> bytes:
        buffer = io.BytesIO()
        frame.to_image().save(buffer, format="JPEG", quality=self.jpeg_quality)
        return buffer.getvalue()
