"""
FrameBroadcaster — job별 WebSocket 클라이언트에게 JPEG 프레임을 브로드캐스트한다.

구조:
  _queues: dict[job_id → list[asyncio.Queue]]

  video_ingest.publish(job_id, jpeg)  →  각 구독자 Queue에 push
  WebSocket handler.subscribe(job_id) →  Queue 생성 후 등록, 연결 해제 시 제거

Queue maxsize=2: 느린 클라이언트가 있어도 오래된 프레임을 버려 지연 누적 방지.
"""

import asyncio
from collections import defaultdict


class FrameBroadcaster:
    def __init__(self) -> None:
        self._queues: dict[int, list[asyncio.Queue]] = defaultdict(list)

    def subscribe(self, job_id: int) -> asyncio.Queue:
        q: asyncio.Queue = asyncio.Queue(maxsize=2)
        self._queues[job_id].append(q)
        return q

    def unsubscribe(self, job_id: int, q: asyncio.Queue) -> None:
        try:
            self._queues[job_id].remove(q)
        except ValueError:
            pass

    def publish(self, job_id: int, jpeg_bytes: bytes) -> None:
        for q in self._queues[job_id]:
            if q.full():
                try:
                    q.get_nowait()  # 오래된 프레임 버리기
                except asyncio.QueueEmpty:
                    pass
            try:
                q.put_nowait(jpeg_bytes)
            except asyncio.QueueFull:
                pass

    def subscriber_count(self, job_id: int) -> int:
        return len(self._queues[job_id])


# 앱 전역 싱글턴
broadcaster = FrameBroadcaster()
