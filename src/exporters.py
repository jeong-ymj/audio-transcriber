"""Save RTZR transcription results as TXT, SRT, and JSON."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


class ExportError(RuntimeError):
    """Raised when output files cannot be created."""


def _utterances(
    transcription: dict[str, Any],
) -> list[dict[str, Any]]:
    """Validate and return results.utterances."""
    results = transcription.get("results")

    if not isinstance(results, dict):
        raise ExportError(
            "전사 결과에 results 객체가 없습니다."
        )

    items = results.get("utterances")

    if not isinstance(items, list):
        raise ExportError(
            "전사 결과에 results.utterances 배열이 없습니다."
        )

    if not all(isinstance(item, dict) for item in items):
        raise ExportError(
            "발화 데이터 중 JSON 객체가 아닌 항목이 있습니다."
        )

    return items


def milliseconds_to_srt_time(
    milliseconds: int,
) -> str:
    """Convert milliseconds to HH:MM:SS,mmm."""
    if (
        isinstance(milliseconds, bool)
        or not isinstance(milliseconds, int)
    ):
        raise TypeError(
            "시간 값은 정수 밀리초여야 합니다."
        )

    if milliseconds < 0:
        raise ValueError(
            "시간 값은 음수가 될 수 없습니다."
        )

    hours, remainder = divmod(
        milliseconds,
        3_600_000,
    )

    minutes, remainder = divmod(
        remainder,
        60_000,
    )

    seconds, millis = divmod(
        remainder,
        1_000,
    )

    return (
        f"{hours:02d}:"
        f"{minutes:02d}:"
        f"{seconds:02d},"
        f"{millis:03d}"
    )


def save_txt(
    transcription: dict[str, Any],
    path: Path,
) -> Path:
    """Save utterance text, one utterance per line."""
    lines: list[str] = []

    for item in _utterances(transcription):
        message = item.get("msg")

        if isinstance(message, str):
            message = message.strip()

            if message:
                lines.append(message)

    content = "\n".join(lines)

    if content:
        content += "\n"

    try:
        path.write_text(
            content,
            encoding="utf-8",
            newline="\n",
        )
    except OSError as exc:
        raise ExportError(
            f"TXT 파일 저장 실패: {exc}"
        ) from exc

    return path


def save_srt(
    transcription: dict[str, Any],
    path: Path,
) -> Path:
    """Save utterances as SRT subtitles."""
    blocks: list[str] = []

    for item in _utterances(transcription):
        message = item.get("msg")
        start_at = item.get("start_at")
        duration = item.get("duration")

        if not isinstance(message, str) or not message.strip():
            continue

        if (
            isinstance(start_at, bool)
            or not isinstance(start_at, int)
            or isinstance(duration, bool)
            or not isinstance(duration, int)
        ):
            raise ExportError(
                "SRT 생성에 필요한 start_at 또는 "
                "duration 형식이 잘못되었습니다."
            )

        if start_at < 0 or duration <= 0:
            raise ExportError(
                "SRT 생성에 필요한 시간 값이 유효하지 않습니다."
            )

        end_at = start_at + duration

        subtitle_number = len(blocks) + 1
        start_time = milliseconds_to_srt_time(start_at)
        end_time = milliseconds_to_srt_time(end_at)

        blocks.append(
            f"{subtitle_number}\n"
            f"{start_time} --> {end_time}\n"
            f"{message.strip()}"
        )

    content = "\n\n".join(blocks)

    if content:
        content += "\n"

    try:
        path.write_text(
            content,
            encoding="utf-8",
            newline="\n",
        )
    except OSError as exc:
        raise ExportError(
            f"SRT 파일 저장 실패: {exc}"
        ) from exc

    return path


def save_json(
    transcription: dict[str, Any],
    path: Path,
) -> Path:
    """Save the complete API response as readable JSON."""
    try:
        with path.open(
            "w",
            encoding="utf-8",
            newline="\n",
        ) as file:
            json.dump(
                transcription,
                file,
                ensure_ascii=False,
                indent=2,
            )
            file.write("\n")

    except (OSError, TypeError, ValueError) as exc:
        raise ExportError(
            f"JSON 파일 저장 실패: {exc}"
        ) from exc

    return path


def save_all_outputs(
    transcription: dict[str, Any],
    output_directory: str | Path,
    base_name: str,
) -> dict[str, Path]:
    """Create TXT, SRT, and JSON files."""
    if not base_name or base_name in {".", ".."}:
        raise ValueError(
            "출력 파일 이름이 올바르지 않습니다."
        )

    output_dir = Path(output_directory)

    try:
        output_dir.mkdir(
            parents=True,
            exist_ok=True,
        )
    except OSError as exc:
        raise ExportError(
            f"출력 폴더 생성 실패: {exc}"
        ) from exc

    paths = {
        "txt": output_dir / f"{base_name}.txt",
        "srt": output_dir / f"{base_name}.srt",
        "json": output_dir / f"{base_name}.json",
    }

    # 변환 과정에서 문제가 생겨도 원본 응답이 남도록
    # JSON을 먼저 저장한다.
    save_json(
        transcription,
        paths["json"],
    )

    save_txt(
        transcription,
        paths["txt"],
    )

    save_srt(
        transcription,
        paths["srt"],
    )

    return paths