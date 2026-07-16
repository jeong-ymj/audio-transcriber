# RTZR STT API 처리 흐름

이 문서는 Audio Transcriber가 RTZR 일반 STT API를 호출하여 오디오 파일을 전사하고, 결과 파일을 생성하는 과정을 설명합니다.

## 전체 흐름

```mermaid
flowchart TD
    A["사용자가 오디오 파일 경로 입력"] --> B["파일 존재 여부·확장자·크기 검증"]
    B --> C[".env에서 인증정보 로드"]
    C --> D["POST /v1/authenticate"]
    D --> E["액세스 토큰 발급"]
    E --> F["POST /v1/transcribe<br/>오디오 파일과 config 전송"]
    F --> G["전사 작업 ID 수신"]
    G --> H["GET /v1/transcribe/{TRANSCRIBE_ID}"]
    H --> I{"전사 상태 확인"}
    I -->|transcribing| J["다음 상태 조회 전 5초 대기"]
    J --> H
    I -->|completed| K["완료 응답 구조 확인"]
    I -->|failed| L["오류 코드와 메시지 출력 후 종료"]
    K --> M["TXT·SRT·JSON 파일 저장"]
```

오디오 전사 요청 후 RTZR 서버는 전사 작업 ID를 반환합니다. 프로그램은 해당 작업 ID로 현재 상태를 조회합니다.

첫 번째 조회에서 상태가 `completed`이면 곧바로 결과를 저장합니다. 상태가 `transcribing`이면 서버가 아직 음성을 처리하고 있다는 뜻이므로, 다음 조회 요청을 보내기 전에 5초 동안 기다립니다.

```text
상태 조회 → transcribing
→ 5초 대기
→ 같은 작업 ID로 상태 다시 조회
→ completed 또는 failed가 될 때까지 반복
```

## 1. 입력 파일 검증

`src/main.py`의 `validate_audio_file()` 함수가 API 요청 전에 입력 파일을 검사합니다.

검사 항목은 다음과 같습니다.

- 입력 경로가 실제로 존재하는가
- 입력 경로가 디렉터리가 아닌 파일인가
- 확장자가 지원 형식에 포함되는가
- 파일 크기가 0바이트보다 큰가
- 파일 크기가 2GB 이하인가

지원 확장자는 다음과 같습니다.

```text
.mp4, .m4a, .mp3, .amr, .flac, .wav
```

검증에 실패하면 RTZR API를 호출하지 않고 오류 메시지를 출력한 뒤 종료합니다.

## 2. 인증정보 로드

`src/main.py`는 프로젝트 루트의 `.env` 파일에서 다음 환경변수를 읽습니다.

```env
RTZR_CLIENT_ID=your_client_id
RTZR_CLIENT_SECRET=your_client_secret
```

둘 중 하나라도 없거나 빈 값이면 인증 요청을 진행하지 않습니다.

실제 인증정보는 소스코드에 직접 작성하지 않으며, `.env`는 Git 추적 대상에서 제외합니다.

## 3. 액세스 토큰 발급

`src/rtzr_client.py`의 `authenticate()` 메서드가 다음 인증 요청을 전송합니다.

```text
POST https://openapi.vito.ai/v1/authenticate
Content-Type: application/x-www-form-urlencoded
```

요청 바디에는 다음 값이 포함됩니다.

```text
client_id={RTZR_CLIENT_ID}
client_secret={RTZR_CLIENT_SECRET}
```

성공 응답은 다음과 같은 형식입니다.

```json
{
  "access_token": "{JWT_TOKEN}",
  "expire_at": 1690377931
}
```

프로그램은 응답의 `access_token`이 문자열이고 빈 값이 아닌지 확인합니다.

발급받은 액세스 토큰은 이후의 전사 요청과 상태 조회 요청에서 인증정보로 사용합니다. 토큰은 파일에 저장하거나 화면에 출력하지 않습니다.

RTZR 액세스 토큰의 만료 기간은 6시간입니다. 이 프로그램은 실행할 때마다 새로운 토큰을 발급받아 해당 실행에서 사용합니다.

## 4. 오디오 전사 작업 요청

`src/rtzr_client.py`의 `create_transcription()` 메서드가 다음 요청을 전송합니다.

```text
POST https://openapi.vito.ai/v1/transcribe
Authorization: Bearer {ACCESS_TOKEN}
```

요청 바디는 `multipart/form-data` 형식이며 다음 두 필드를 포함합니다.

| 필드 | 내용 |
| --- | --- |
| `file` | 사용자가 지정한 오디오 파일 |
| `config` | JSON 문자열로 변환한 STT 설정 |

현재 프로그램에서 사용하는 설정은 다음과 같습니다.

```json
{
  "model_name": "sommers",
  "language": "ko",
  "use_diarization": false,
  "use_itn": true,
  "use_disfluency_filter": true,
  "use_profanity_filter": false,
  "use_paragraph_splitter": true,
  "domain": "GENERAL"
}
```

각 설정의 의미는 다음과 같습니다.

| 설정 | 의미 |
| --- | --- |
| `model_name` | RTZR의 `sommers` 음성인식 모델 사용 |
| `language` | 입력 음성의 언어를 한국어로 지정 |
| `use_diarization` | 화자 분리 기능을 사용하지 않음 |
| `use_itn` | 영어·숫자·단위 표기 변환 기능 사용 |
| `use_disfluency_filter` | 간투어 필터 사용 |
| `use_profanity_filter` | 비속어 필터를 사용하지 않음 |
| `use_paragraph_splitter` | 문단 나누기 기능 사용 |
| `domain` | 일반 음성 유형인 `GENERAL` 도메인 사용 |

전사 요청이 성공하면 다음과 같이 전사 작업 ID가 반환됩니다.

```json
{
  "id": "{TRANSCRIBE_ID}"
}
```

프로그램은 응답의 `id`가 문자열이고 빈 값이 아닌지 확인한 후 상태 조회를 시작합니다.

## 5. 전사 상태 조회

`src/rtzr_client.py`의 `get_transcription()` 메서드는 전사 작업 ID를 이용하여 다음 요청을 보냅니다.

```text
GET https://openapi.vito.ai/v1/transcribe/{TRANSCRIBE_ID}
Authorization: Bearer {ACCESS_TOKEN}
```

RTZR 일반 STT API는 전사 작업의 상태를 반복해서 조회하는 Polling 방식으로 결과를 확인합니다.

상태별 의미와 프로그램의 처리는 다음과 같습니다.

| 상태 | 의미 | 프로그램 처리 |
| --- | --- | --- |
| `transcribing` | RTZR 서버가 전사 작업을 처리하고 있음 | 다음 상태 조회 전 5초 대기 |
| `completed` | 전사 작업 완료 | 완료 응답을 확인하고 결과 파일 생성 |
| `failed` | 전사 작업 실패 | 오류 코드와 메시지를 출력하고 종료 |

5초 대기는 오디오 업로드를 기다리는 시간이 아니라, 상태가 `transcribing`일 때 다음 상태 조회 요청을 보내기 전까지 기다리는 시간입니다.

```text
GET 상태 조회
→ transcribing이면 5초 대기
→ 같은 작업 ID로 GET 요청
→ completed 또는 failed가 될 때까지 반복
```

첫 번째 상태 조회에서 이미 `completed`가 반환되면 5초 대기 없이 바로 결과 파일을 생성합니다.

Polling 간격은 RTZR 공식 권장값인 5초를 사용합니다. 너무 짧은 간격으로 반복 조회하면 요청 제한 오류가 발생할 수 있습니다.

프로그램은 전사 결과를 무한정 기다리지 않도록 전체 대기시간을 제한하며, 제한 시간을 초과하면 오류 메시지를 출력하고 종료합니다.

## 6. 완료 응답 확인

전사가 완료되면 다음과 같은 응답을 받을 수 있습니다.

```json
{
  "id": "{TRANSCRIBE_ID}",
  "status": "completed",
  "results": {
    "utterances": [
      {
        "start_at": 727,
        "duration": 7250,
        "msg": "음성 인식 프로그램 테스트입니다.",
        "spk": 0,
        "lang": "ko"
      }
    ]
  }
}
```

주요 필드의 의미는 다음과 같습니다.

| 필드 | 의미 |
| --- | --- |
| `id` | 전사 작업 ID |
| `status` | 전사 작업 상태 |
| `results.utterances` | 인식된 발화 목록 |
| `start_at` | 발화가 시작된 시각으로, 단위는 밀리초 |
| `duration` | 발화가 지속된 시간으로, 단위는 밀리초 |
| `msg` | 인식된 발화 텍스트 |
| `spk` | 화자 또는 채널을 구분하는 ID |
| `lang` | 발화의 언어 코드 |

프로그램은 결과 파일을 생성하기 전에 다음 구조를 확인합니다.

- `status`가 `completed`인가
- `results`가 JSON 객체인가
- `results.utterances`가 배열인가
- 각 발화 항목이 JSON 객체인가
- 파일 생성에 필요한 값의 형식이 유효한가

필수 응답 구조가 없거나 올바르지 않으면 결과 파일을 정상적으로 생성하지 않고 오류 메시지를 출력합니다.

전사가 완료됐지만 인식된 발화가 없는 경우에는 주의 메시지를 출력합니다.

## 7. 결과 파일 생성

`src/exporters.py`는 완료 응답을 사용하여 TXT, SRT, JSON 파일을 생성합니다.

생성된 파일은 프로젝트 루트의 `outputs/` 폴더에 저장됩니다.

### TXT

각 발화 항목의 `msg`를 추출하여 한 줄씩 저장합니다.

```text
outputs/sample.txt
```

### SRT

각 발화의 시작 시각과 종료 시각을 계산하여 SRT 자막 형식으로 저장합니다.

```text
시작 시각 = start_at
종료 시각 = start_at + duration
```

밀리초 단위의 시간은 다음 형식으로 변환합니다.

```text
HH:MM:SS,mmm
```

SRT 결과 예시는 다음과 같습니다.

```text
1
00:00:00,727 --> 00:00:07,977
음성 인식 프로그램 테스트입니다.
```

### JSON

작업 ID, 처리 상태, 발화 텍스트와 시간 정보 등이 포함된 완료 응답 전체를 JSON 형식으로 저장합니다.

```text
outputs/sample.json
```

입력 파일명이 `sample.m4a`라면 다음 세 파일이 생성됩니다.

```text
outputs/
├── sample.txt
├── sample.srt
└── sample.json
```

세 결과 파일은 UTF-8 인코딩으로 저장됩니다.

동일한 이름의 입력 파일을 다시 실행하면 기존 결과 파일을 덮어씁니다.

## 8. 오류 처리

프로그램은 다음 오류를 구분하여 처리합니다.

- 입력 파일이 없거나 지원하지 않는 형식인 경우
- `.env` 또는 인증정보가 없는 경우
- API가 HTTP 오류 응답을 반환한 경우
- 네트워크 연결 또는 API 요청 시간이 초과된 경우
- API 응답이 JSON 형식이 아니거나 필수 필드가 없는 경우
- 인증 응답에 `access_token`이 없는 경우
- 전사 요청 응답에 작업 ID가 없는 경우
- 전사 상태가 `failed`인 경우
- 예상하지 못한 전사 상태가 반환된 경우
- 전체 전사 대기시간을 초과한 경우
- 출력 폴더 생성 또는 결과 파일 저장에 실패한 경우

RTZR API가 오류 코드와 메시지를 반환하면 이를 사용자에게 표시합니다. 단, `RTZR_CLIENT_SECRET`과 액세스 토큰은 오류 메시지에 포함하지 않습니다.

오류별 확인 방법은 [문제 해결 가이드](troubleshooting.md)를 참고하세요.

## 참고 자료

- [RTZR STT OpenAPI 시작하기](https://developers.rtzr.ai/docs/)
- [RTZR 인증 가이드](https://developers.rtzr.ai/docs/authentications/)
- [RTZR 일반 STT](https://developers.rtzr.ai/docs/stt-file/)