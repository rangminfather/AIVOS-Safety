"""
Step 10 — WebSocket 실시간 스트리밍

ws://localhost:8000/ws/stream/{job_id}
  → FrameBroadcaster에서 JPEG 프레임을 꺼내 클라이언트로 전송
  → 여러 클라이언트가 동시에 같은 job을 구독 가능
  → 클라이언트 연결 해제 시 자동 구독 취소
"""

import asyncio
import logging

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.services.frame_broadcaster import broadcaster

logger = logging.getLogger(__name__)
router = APIRouter()


@router.websocket("/ws/stream/{job_id}")
async def stream_job(websocket: WebSocket, job_id: int):
    await websocket.accept()
    q = broadcaster.subscribe(job_id)
    logger.info(
        f"[Stream] job {job_id} 구독 시작 "
        f"(현재 구독자: {broadcaster.subscriber_count(job_id)})"
    )

    try:
        while True:
            try:
                jpeg_bytes: bytes = await asyncio.wait_for(q.get(), timeout=5.0)
                await websocket.send_bytes(jpeg_bytes)
            except asyncio.TimeoutError:
                # 프레임이 없을 때(job 미실행 등) ping으로 연결 유지
                try:
                    await websocket.send_text("ping")
                except Exception:
                    break
    except WebSocketDisconnect:
        pass
    except Exception as e:
        logger.warning(f"[Stream] job {job_id} 스트림 오류: {e}")
    finally:
        broadcaster.unsubscribe(job_id, q)
        logger.info(f"[Stream] job {job_id} 구독 해제")
