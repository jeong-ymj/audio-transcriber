"""RTZR file STT API client."""

from __future__ import annotations

import json
import mimetypes
import time
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any

import requests


class RTZRAPIError(RuntimeError):
    """Raised when RTZR API communication or processing fails."""


def _response_error(response: requests.Response) -> str:
    """Return a readable error message without exposing request credentials."""
    try:
        payload = response.json()
    except ValueError:
        payload = {}

    if isinstance(payload, dict):
        code = payload.get("code")
        message = payload.get("msg") or payload.get("message")

        nested = payload.get("error")
        if isinstance(nested, dict):
            code = code or nested.get("code")
            message = message or nested.get("message") or nested.get("msg")

        if code and message:
            return f"{code}: {message}"
        if message:
            return str(message)
        if code:
            return str(code)

    return response.reason or "세부 오류 메시지 없음"


def _json_object(
    response: requests.Response,
    action: str,
) -> dict[str, Any]:
    """Validate HTTP status and return a JSON object."""
    if not response.ok:
        raise RTZRAPIError(
            f"{action} 실패 "
            f"(HTTP {response.status_code}, {_response_error(response)})"
        )

    try:
        payload = response.json()
    except ValueError as exc:
        raise RTZRAPIError(
            f"{action} 응답이 올바른 JSON 형식이 아닙니다."
        ) from exc

    if not isinstance(payload, dict):
        raise RTZRAPIError(
            f"{action} 응답이 JSON 객체 형식이 아닙니다."
        )

    return payload


class RTZRClient:
    """Client for authentication, file transcription, and result polling."""

    BASE_URL = "https://openapi.vito.ai"

    def __init__(self, client_id: str, client_secret: str) -> None:
        if not client_id.strip() or not client_secret.strip():
            raise ValueError(
                "RTZR_CLIENT_ID와 RTZR_CLIENT_SECRET을 "
                "모두 설정해야 합니다."
            )

        self._client_id = client_id.strip()
        self._client_secret = client_secret.strip()
        self._access_token: str | None = None

        self._session = requests.Session()
        self._session.headers.update(
            {
                "Accept": "application/json",
                "User-Agent": "audio-transcriber/1.0",
            }
        )

    def __enter__(self) -> "RTZRClient":
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    def close(self) -> None:
        """Close the HTTP session."""
        self._session.close()

    def authenticate(self) -> None:
        """Authenticate and store the returned access token."""
        try:
            response = self._session.post(
                f"{self.BASE_URL}/v1/authenticate",
                data={
                    "client_id": self._client_id,
                    "client_secret": self._client_secret,
                },
                timeout=(10, 30),
            )
        except requests.Timeout as exc:
            raise RTZRAPIError(
                "인증 요청 시간이 초과되었습니다."
            ) from exc
        except requests.RequestException as exc:
            raise RTZRAPIError(
                f"인증 요청 중 네트워크 오류가 발생했습니다: {exc}"
            ) from exc

        payload = _json_object(response, "RTZR API 인증")
        access_token = payload.get("access_token")

        if not isinstance(access_token, str) or not access_token:
            raise RTZRAPIError(
                "인증 응답에 access_token이 없거나 "
                "형식이 올바르지 않습니다."
            )

        self._access_token = access_token

    def _auth_headers(self) -> dict[str, str]:
        if self._access_token is None:
            raise RTZRAPIError(
                "먼저 authenticate()를 호출해야 합니다."
            )

        return {
            "Authorization": f"Bearer {self._access_token}"
        }

    def create_transcription(
        self,
        audio_path: str | Path,
        config: Mapping[str, Any],
    ) -> str:
        """Upload an audio file and return its transcription job ID."""
        path = Path(audio_path)

        mime_type = (
            mimetypes.guess_type(path.name)[0]
            or "application/octet-stream"
        )

        try:
            with path.open("rb") as audio_file:
                response = self._session.post(
                    f"{self.BASE_URL}/v1/transcribe",
                    headers=self._auth_headers(),
                    data={
                        "config": json.dumps(
                            dict(config),
                            ensure_ascii=False,
                        )
                    },
                    files={
                        "file": (
                            path.name,
                            audio_file,
                            mime_type,
                        )
                    },
                    timeout=(15, 600),
                )
        except OSError as exc:
            raise RTZRAPIError(
                f"오디오 파일을 열 수 없습니다: {exc}"
            ) from exc
        except requests.Timeout as exc:
            raise RTZRAPIError(
                "오디오 업로드 또는 전사 요청 시간이 초과되었습니다."
            ) from exc
        except requests.RequestException as exc:
            raise RTZRAPIError(
                f"전사 요청 중 네트워크 오류가 발생했습니다: {exc}"
            ) from exc

        payload = _json_object(
            response,
            "오디오 전사 요청",
        )

        transcribe_id = payload.get("id")

        if not isinstance(transcribe_id, str) or not transcribe_id:
            raise RTZRAPIError(
                "전사 요청 응답에 작업 ID(id)가 없거나 "
                "형식이 올바르지 않습니다."
            )

        return transcribe_id

    def get_transcription(
        self,
        transcribe_id: str,
    ) -> dict[str, Any]:
        """Return the current status/result of a transcription job."""
        try:
            response = self._session.get(
                f"{self.BASE_URL}/v1/transcribe/{transcribe_id}",
                headers=self._auth_headers(),
                timeout=(10, 30),
            )
        except requests.Timeout as exc:
            raise RTZRAPIError(
                "전사 상태 조회 시간이 초과되었습니다."
            ) from exc
        except requests.RequestException as exc:
            raise RTZRAPIError(
                f"전사 상태 조회 중 네트워크 오류가 발생했습니다: {exc}"
            ) from exc

        return _json_object(
            response,
            "전사 상태 조회",
        )

    def wait_for_completion(
        self,
        transcribe_id: str,
        *,
        poll_interval_seconds: float = 5.0,
        timeout_seconds: float = 3600.0,
        on_poll: Callable[[int], None] | None = None,
    ) -> dict[str, Any]:
        """Poll until the transcription completes or fails."""
        if poll_interval_seconds < 5:
            raise ValueError(
                "Polling 간격은 5초 이상이어야 합니다."
            )

        if timeout_seconds <= 0:
            raise ValueError(
                "최대 대기시간은 0초보다 커야 합니다."
            )

        deadline = time.monotonic() + timeout_seconds
        poll_count = 0

        while time.monotonic() < deadline:
            result = self.get_transcription(transcribe_id)
            poll_count += 1

            status = result.get("status")

            if status == "completed":
                results = result.get("results")

                utterances = (
                    results.get("utterances")
                    if isinstance(results, dict)
                    else None
                )

                if not isinstance(utterances, list):
                    raise RTZRAPIError(
                        "완료 응답에 results.utterances가 없습니다."
                    )

                return result

            if status == "failed":
                error = result.get("error")

                if isinstance(error, dict):
                    code = error.get("code", "UNKNOWN")
                    message = (
                        error.get("message")
                        or error.get("msg")
                        or "세부 메시지 없음"
                    )

                    raise RTZRAPIError(
                        f"전사 작업 실패 ({code}: {message})"
                    )

                raise RTZRAPIError(
                    "전사 작업이 실패했습니다."
                )

            if status != "transcribing":
                raise RTZRAPIError(
                    f"알 수 없는 전사 상태를 받았습니다: {status!r}"
                )

            if on_poll is not None:
                on_poll(poll_count)

            remaining = deadline - time.monotonic()

            if remaining > 0:
                time.sleep(
                    min(
                        poll_interval_seconds,
                        remaining,
                    )
                )

        raise TimeoutError(
            f"전사 결과를 {int(timeout_seconds)}초 안에 "
            "받지 못했습니다."
        )