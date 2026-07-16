"""CLI entry point for the audio transcription tool."""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

from exporters import ExportError, save_all_outputs
from rtzr_client import RTZRAPIError, RTZRClient


PROJECT_ROOT = Path(__file__).resolve().parents[1]
ENV_FILE = PROJECT_ROOT / ".env"
OUTPUT_DIRECTORY = PROJECT_ROOT / "outputs"

SUPPORTED_EXTENSIONS = {
    ".mp4",
    ".m4a",
    ".mp3",
    ".amr",
    ".flac",
    ".wav",
}

MAX_FILE_SIZE_BYTES = 2 * 1024 * 1024 * 1024

STT_CONFIG: dict[str, Any] = {
    "model_name": "sommers",
    "language": "ko",
    "use_diarization": False,
    "use_itn": True,
    "use_disfluency_filter": True,
    "use_profanity_filter": False,
    "use_paragraph_splitter": True,
    "domain": "GENERAL",
}


def build_parser() -> argparse.ArgumentParser:
    """Create the CLI argument parser."""
    parser = argparse.ArgumentParser(
        description=(
            "오디오 파일을 RTZR STT API로 전사하고 "
            "TXT, SRT, JSON 파일을 생성합니다."
        )
    )

    parser.add_argument(
        "audio_file",
        type=Path,
        help="전사할 오디오 파일 경로",
    )

    parser.add_argument(
        "--timeout",
        type=int,
        default=3600,
        metavar="SECONDS",
        help=(
            "전사 완료 최대 대기시간"
            "(초, 기본값: 3600)"
        ),
    )

    return parser


def validate_audio_file(path: Path) -> Path:
    """Validate the input audio file."""
    resolved = path.expanduser().resolve()

    if not resolved.exists():
        raise FileNotFoundError(
            f"입력 파일을 찾을 수 없습니다: {path}"
        )

    if not resolved.is_file():
        raise ValueError(
            f"입력 경로가 파일이 아닙니다: {path}"
        )

    extension = resolved.suffix.lower()

    if extension not in SUPPORTED_EXTENSIONS:
        supported = ", ".join(
            sorted(SUPPORTED_EXTENSIONS)
        )

        raise ValueError(
            "지원하지 않는 파일 형식입니다: "
            f"{extension or '(확장자 없음)'}\n"
            f"지원 형식: {supported}"
        )

    try:
        file_size = resolved.stat().st_size
    except OSError as exc:
        raise OSError(
            f"입력 파일 정보를 읽을 수 없습니다: {exc}"
        ) from exc

    if file_size == 0:
        raise ValueError(
            "입력 오디오 파일이 비어 있습니다."
        )

    if file_size > MAX_FILE_SIZE_BYTES:
        raise ValueError(
            "입력 파일이 RTZR 제한인 2GB를 초과합니다."
        )

    return resolved


def load_credentials() -> tuple[str, str]:
    """Load credentials from the project-root .env file."""
    load_dotenv(
        dotenv_path=ENV_FILE,
        override=False,
    )

    client_id = os.getenv(
        "RTZR_CLIENT_ID",
        "",
    ).strip()

    client_secret = os.getenv(
        "RTZR_CLIENT_SECRET",
        "",
    ).strip()

    if not client_id or not client_secret:
        raise ValueError(
            "RTZR_CLIENT_ID 또는 RTZR_CLIENT_SECRET이 "
            "설정되지 않았습니다.\n"
            f".env 파일을 확인하세요: {ENV_FILE}"
        )

    return client_id, client_secret


def print_polling_progress(count: int) -> None:
    """Print polling progress without exposing the job ID."""
    print(
        f"      전사 처리 중... "
        f"(상태 확인 {count}회)",
        flush=True,
    )


def run(args: argparse.Namespace) -> int:
    """Run the complete transcription workflow."""
    print("[1/4] 입력 파일을 확인합니다.")

    audio_path = validate_audio_file(
        args.audio_file
    )

    client_id, client_secret = load_credentials()

    print(f"      입력 파일: {audio_path.name}")

    with RTZRClient(
        client_id,
        client_secret,
    ) as client:
        print("[2/4] RTZR API 인증을 진행합니다.")

        client.authenticate()

        print("      인증에 성공했습니다.")

        print("[3/4] 오디오 전사 작업을 요청합니다.")

        transcribe_id = client.create_transcription(
            audio_path,
            STT_CONFIG,
        )

        print(
            "      요청이 접수되었습니다. "
            "5초 간격으로 상태를 확인합니다."
        )

        transcription = client.wait_for_completion(
            transcribe_id,
            poll_interval_seconds=5,
            timeout_seconds=args.timeout,
            on_poll=print_polling_progress,
        )

    print(
        "[4/4] 전사가 완료되었습니다. "
        "결과 파일을 저장합니다."
    )

    output_paths = save_all_outputs(
        transcription,
        output_directory=OUTPUT_DIRECTORY,
        base_name=audio_path.stem,
    )

    results = transcription.get("results", {})
    utterances = (
        results.get("utterances", [])
        if isinstance(results, dict)
        else []
    )

    if len(utterances) == 0:
        print(
            "주의: 완료되었지만 인식된 발화가 없습니다."
        )

    print("\n생성된 파일:")
    print(f"- TXT : {output_paths['txt']}")
    print(f"- SRT : {output_paths['srt']}")
    print(f"- JSON: {output_paths['json']}")

    return 0


def main() -> int:
    """Parse arguments and return a process exit code."""
    parser = build_parser()
    args = parser.parse_args()

    if args.timeout <= 0:
        parser.error(
            "--timeout은 1 이상의 정수여야 합니다."
        )

    try:
        return run(args)

    except KeyboardInterrupt:
        print(
            "\n오류: 사용자가 작업을 중단했습니다.",
            file=sys.stderr,
        )
        return 130

    except (
        FileNotFoundError,
        ValueError,
        OSError,
        RTZRAPIError,
        ExportError,
        TimeoutError,
    ) as exc:
        print(
            f"오류: {exc}",
            file=sys.stderr,
        )
        return 1


if __name__ == "__main__":
    raise SystemExit(main())