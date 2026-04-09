"""
카메라 자동 탐색 API

POST /camera/probe
- IP, 계정, 비밀번호로 포트 탐색
- 웹 응답 기반 제조사 추정
- RTSP 후보 주소 생성
- 추천 웹 접속 주소와 추천 RTSP 주소 반환
"""

from __future__ import annotations

import socket
import threading
import time
from urllib.parse import quote

import cv2
import httpx
from fastapi import APIRouter
from pydantic import BaseModel, Field

router = APIRouter(prefix="/camera", tags=["camera"])

RTSP_PATTERNS: dict[str, list[str]] = {
    "hikvision": [
        "rtsp://{user}:{pwd}@{ip}:{port}/Streaming/Channels/101",
        "rtsp://{user}:{pwd}@{ip}:{port}/Streaming/Channels/1",
        "rtsp://{user}:{pwd}@{ip}:{port}/Streaming/Channels/102",
        "rtsp://{user}:{pwd}@{ip}:{port}/ISAPI/Streaming/Channels/101",
        "rtsp://{user}:{pwd}@{ip}:{port}/h264/ch1/main/av_stream",
        "rtsp://{user}:{pwd}@{ip}:{port}/h264/ch1/sub/av_stream",
    ],
    "dahua": [
        "rtsp://{user}:{pwd}@{ip}:{port}/cam/realmonitor?channel=1&subtype=0",
        "rtsp://{user}:{pwd}@{ip}:{port}/cam/realmonitor?channel=1&subtype=1",
    ],
    "axis": [
        "rtsp://{user}:{pwd}@{ip}:{port}/axis-media/media.amp",
        "rtsp://{user}:{pwd}@{ip}:{port}/mpeg4/media.amp",
    ],
    "hanwha": [
        "rtsp://{user}:{pwd}@{ip}:{port}/profile1/media.smp",
        "rtsp://{user}:{pwd}@{ip}:{port}/profile2/media.smp",
        "rtsp://{user}:{pwd}@{ip}:{port}/video1",
        "rtsp://{user}:{pwd}@{ip}:{port}/profile1",
    ],
    "idis": [
        "rtsp://{user}:{pwd}@{ip}:{port}/trackID=1",
        "rtsp://{user}:{pwd}@{ip}:{port}/video1",
    ],
    "generic": [
        "rtsp://{user}:{pwd}@{ip}:{port}/Streaming/Channels/101",
        "rtsp://{user}:{pwd}@{ip}:{port}/cam/realmonitor?channel=1&subtype=0",
        "rtsp://{user}:{pwd}@{ip}:{port}/unicast/c1/s0/live",
        "rtsp://{user}:{pwd}@{ip}:{port}/stream1",
        "rtsp://{user}:{pwd}@{ip}:{port}/stream2",
        "rtsp://{user}:{pwd}@{ip}:{port}/video1",
        "rtsp://{user}:{pwd}@{ip}:{port}/live",
        "rtsp://{user}:{pwd}@{ip}:{port}/live/ch00_0",
        "rtsp://{user}:{pwd}@{ip}:{port}/ch01",
        "rtsp://{user}:{pwd}@{ip}:{port}/onvif1",
        "rtsp://{user}:{pwd}@{ip}:{port}/cam1",
        "rtsp://{user}:{pwd}@{ip}:{port}/h264",
        "rtsp://{user}:{pwd}@{ip}:{port}/",
    ],
}

MANUFACTURER_KEYWORDS: dict[str, list[str]] = {
    "hikvision": ["hikvision", "hik-connect", "ivms"],
    "dahua": ["dahua", "dh-", "lechange"],
    "axis": ["axis", "vapix"],
    "hanwha": ["hanwha", "samsung techwin", "wisenet"],
    "idis": ["idis", "direc"],
}

MANUFACTURER_PORT_HINTS: dict[str, set[int]] = {
    "hikvision": {8000},
    "dahua": {37777},
}


def _encode_pwd(pwd: str) -> str:
    return quote(pwd, safe="")


def _check_port(ip: str, port: int, timeout: float = 0.8) -> bool:
    try:
        with socket.create_connection((ip, port), timeout=timeout):
            return True
    except (OSError, ConnectionRefusedError, TimeoutError):
        return False


def _detect_manufacturer(ip: str, http_ports: list[int]) -> str:
    for port in http_ports:
        try:
            url = f"http://{ip}:{port}"
            with httpx.Client(timeout=1.8, verify=False, follow_redirects=True) as client:
                res = client.get(url)
                text = (res.text + str(res.headers)).lower()
                for brand, keywords in MANUFACTURER_KEYWORDS.items():
                    if any(keyword in text for keyword in keywords):
                        return brand
        except Exception:
            continue
    return "generic"


def _detect_manufacturer_by_ports(open_ports: list[int]) -> str:
    port_set = set(open_ports)
    for brand, hinted_ports in MANUFACTURER_PORT_HINTS.items():
        if port_set & hinted_ports:
            return brand
    return "generic"


def _test_rtsp(url: str, timeout: float = 1.8) -> bool:
    result = [False]

    def _try() -> None:
        cap = cv2.VideoCapture(url)
        if cap.isOpened():
            ret, _ = cap.read()
            result[0] = bool(ret)
        cap.release()

    worker = threading.Thread(target=_try, daemon=True)
    worker.start()
    worker.join(timeout=timeout)
    return result[0]


def _build_url(pattern: str, user: str, pwd: str, ip: str, port: int) -> str:
    return pattern.format(
        user=quote(user, safe=""),
        pwd=_encode_pwd(pwd),
        ip=ip,
        port=port,
    )


def _build_candidate_urls(ip: str, username: str, password: str, manufacturer: str, ports: list[int]) -> list[str]:
    patterns = RTSP_PATTERNS.get(manufacturer, [])
    if manufacturer != "generic":
        patterns = patterns + RTSP_PATTERNS["generic"]

    candidates: list[str] = []
    seen: set[str] = set()
    for port in ports:
        for pattern in patterns:
            url = _build_url(pattern, username, password, ip, port)
            if url in seen:
                continue
            seen.add(url)
            candidates.append(url)
    return candidates


class ProbeRequest(BaseModel):
    ip: str
    username: str
    password: str
    rtsp_ports: list[int] = Field(default_factory=lambda: [554, 8554, 10554, 5544, 1935])
    http_ports: list[int] = Field(default_factory=lambda: [80, 8080, 8000, 443])
    vendor_ports: list[int] = Field(default_factory=lambda: [8000, 37777])


class ProbeResult(BaseModel):
    open_rtsp_ports: list[int]
    open_http_ports: list[int]
    manufacturer: str
    web_ui_url: str | None
    working_urls: list[str]
    candidate_urls: list[str]
    recommended_rtsp_url: str | None
    recommended_web_urls: list[str]
    diagnostics: list[str]
    tried_count: int
    elapsed_sec: float


@router.post("/probe", response_model=ProbeResult)
def probe_camera(req: ProbeRequest) -> ProbeResult:
    t0 = time.time()

    open_rtsp = [port for port in req.rtsp_ports if _check_port(req.ip, port)]
    open_http = [port for port in req.http_ports if _check_port(req.ip, port)]
    open_vendor = [port for port in req.vendor_ports if _check_port(req.ip, port)]

    manufacturer = _detect_manufacturer(req.ip, open_http) if open_http else "generic"
    if manufacturer == "generic" and open_vendor:
        manufacturer = _detect_manufacturer_by_ports(open_vendor)

    web_ui = f"http://{req.ip}:{open_http[0]}" if open_http else None
    ports_to_try = open_rtsp or [554, 8554]
    candidate_urls = _build_candidate_urls(req.ip, req.username, req.password, manufacturer, ports_to_try)

    working_urls: list[str] = []
    tried = 0
    for url in candidate_urls[:10]:
        tried += 1
        if _test_rtsp(url):
            working_urls.append(url)
            if len(working_urls) >= 3:
                break

    recommended_rtsp_url = working_urls[0] if working_urls else (candidate_urls[0] if candidate_urls else None)
    recommended_web_urls = [f"http://{req.ip}:{port}" for port in open_http[:2]]

    diagnostics: list[str] = []
    if open_rtsp:
        diagnostics.append(f"RTSP 포트 열림: {', '.join(str(port) for port in open_rtsp)}")
    else:
        diagnostics.append("RTSP 포트를 직접 확인하지 못해 기본 포트 후보로 추정했습니다.")

    if open_http:
        diagnostics.append(f"웹 접속 포트 열림: {', '.join(str(port) for port in open_http)}")
    else:
        diagnostics.append("웹 포트 응답이 없어 RTSP 패턴 위주로 추정했습니다.")

    if open_vendor:
        diagnostics.append(f"제조사 힌트 포트 감지: {', '.join(str(port) for port in open_vendor)}")

    if manufacturer != "generic":
        diagnostics.append(f"제조사 추정: {manufacturer}")
    else:
        diagnostics.append("제조사는 확정하지 못했지만, 현장 다빈도 RTSP 패턴을 우선 제시합니다.")

    if recommended_rtsp_url:
        diagnostics.append("상단 추천 RTSP 주소부터 우선 연결을 시도하면 됩니다.")

    return ProbeResult(
        open_rtsp_ports=open_rtsp,
        open_http_ports=open_http,
        manufacturer=manufacturer,
        web_ui_url=web_ui,
        working_urls=working_urls,
        candidate_urls=candidate_urls[:10],
        recommended_rtsp_url=recommended_rtsp_url,
        recommended_web_urls=recommended_web_urls,
        diagnostics=diagnostics,
        tried_count=tried,
        elapsed_sec=round(time.time() - t0, 1),
    )
