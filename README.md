# Audio Transcriber

RTZR STT OpenAPI를 사용하여 로컬 오디오 파일을 전사하고, 결과를 TXT, SRT, JSON 형식으로 저장하는 Python 명령줄(CLI) 도구입니다.

사용자가 오디오 파일 경로를 입력하면 프로그램은 RTZR 인증 토큰 발급, 오디오 파일 업로드, 전사 상태 조회, 결과 파일 저장을 순서대로 수행합니다.

## 주요 기능

- `.env`의 인증정보를 이용한 RTZR 액세스 토큰 발급
- 명령줄에서 입력한 로컬 오디오 파일을 RTZR STT OpenAPI에 업로드하여 전사
- 전사 작업 ID를 이용해 완료될 때까지 5초 간격으로 상태 조회
- 전사 결과를 TXT, SRT, JSON 세 가지 형식으로 저장
- 입력 파일의 존재 여부, 지원 확장자, 파일 크기 검사
- 인증 실패, 네트워크 오류, 전사 실패 및 파일 저장 오류 처리

## 동작 방식

1. 프로젝트 루트의 `.env`에서 `RTZR_CLIENT_ID`와 `RTZR_CLIENT_SECRET`을 읽습니다.
2. `POST /v1/authenticate`를 호출하여 액세스 토큰을 발급받습니다.
3. 액세스 토큰과 오디오 파일을 사용하여 `POST /v1/transcribe`를 호출합니다.
4. 응답으로 받은 전사 작업 ID를 이용해 `GET /v1/transcribe/{id}`를 5초 간격으로 조회합니다.
5. 작업 상태가 `completed`가 되면 전사 응답을 TXT, SRT, JSON 파일로 저장합니다.
6. 작업 상태가 `failed`이면 오류 메시지를 출력하고 종료합니다.

자세한 내용은 [API 처리 흐름 문서](docs/api-flow.md)를 참고하세요.

## 지원 오디오 형식

| 형식 | 확장자 |
| --- | --- |
| MPEG-4 Audio/Video | `.m4a`, `.mp4` |
| MP3 | `.mp3` |
| Adaptive Multi-Rate | `.amr` |
| Free Lossless Audio Codec | `.flac` |
| Waveform Audio | `.wav` |

RTZR 일반 STT API의 최대 파일 크기는 2GB이고, 최대 인식 가능 시간은 4시간입니다.

## 실행 환경 및 준비사항

- Python 3.10 이상
- 인터넷 연결
- RTZR Developers에 등록한 애플리케이션
- 발급받은 `RTZR_CLIENT_ID`와 `RTZR_CLIENT_SECRET`

인증정보가 없다면 [RTZR Developers](https://developers.rtzr.ai/)에 가입한 뒤 콘솔에서 애플리케이션을 등록하고 `client_id`와 `client_secret`을 발급받아야 합니다.

실제 동작을 확인한 환경:

- Windows
- Python 3.13.2

## 프로젝트 구조

```text
audio-transcriber/
├── src/
│   ├── main.py
│   ├── rtzr_client.py
│   └── exporters.py
├── docs/
│   ├── api-flow.md
│   └── troubleshooting.md
├── outputs/
│   └── .gitkeep
├── .env.example
├── .gitignore
├── requirements.txt
└── README.md
```

각 파일의 역할은 다음과 같습니다.

| 파일 | 역할 |
| --- | --- |
| `src/main.py` | CLI 인자 처리, 입력 검증, 전체 실행 흐름 제어 |
| `src/rtzr_client.py` | RTZR 인증, 전사 요청, 상태 조회 및 API 오류 처리 |
| `src/exporters.py` | 전사 결과를 TXT, SRT, JSON으로 저장 |
| `docs/api-flow.md` | 인증부터 결과 저장까지의 API 처리 흐름 설명 |
| `docs/troubleshooting.md` | 실행 중 발생할 수 있는 문제와 해결 방법 |
| `.env.example` | 환경변수 작성 형식 예시 |
| `.gitignore` | 인증정보, 가상환경, 오디오 및 생성 결과 제외 |

## 설치 방법

이 문서에서 프로젝트 루트는 `README.md`가 위치한 `audio-transcriber` 폴더를 의미합니다.

### 1. 저장소 내려받기

```bash
git clone https://github.com/jeong-ymj/audio-transcriber.git
cd audio-transcriber
```

### 2. 가상환경 생성

Windows:

```bat
python -m venv .venv
```

macOS/Linux:

```bash
python3 -m venv .venv
```

### 3. 가상환경 활성화

Windows CMD:

```bat
.venv\Scripts\activate.bat
```

Windows PowerShell:

```powershell
.venv\Scripts\Activate.ps1
```

macOS/Linux:

```bash
source .venv/bin/activate
```

가상환경이 활성화되면 일반적으로 터미널 프롬프트 앞에 `(.venv)`가 표시됩니다.

가상환경을 활성화한 후에는 아래 설치 및 실행 명령에서 `python`을 사용합니다.

### 4. 필요한 Python 패키지 설치

프로그램 실행에 필요한 패키지를 설치합니다.

```bash
python -m pip install -r requirements.txt
```

## 환경변수 설정

프로젝트 루트에서 `.env.example`을 복사하여 `.env`를 만듭니다.

Windows CMD:

```bat
copy .env.example .env
```

Windows PowerShell:

```powershell
Copy-Item .env.example .env
```

macOS/Linux:

```bash
cp .env.example .env
```

생성된 `.env`를 열고 RTZR Developers에서 발급받은 값으로 수정합니다.

```env
RTZR_CLIENT_ID=your_client_id
RTZR_CLIENT_SECRET=your_client_secret
```

주의사항:

- 변수 이름 `RTZR_CLIENT_ID`와 `RTZR_CLIENT_SECRET`을 변경하지 마세요.
- `your_client_id`와 `your_client_secret`을 실제 발급값으로 교체하세요.
- `.env`를 Git에 커밋하지 마세요.
- `RTZR_CLIENT_SECRET`과 액세스 토큰을 화면, 문서 또는 GitHub에 공개하지 마세요.

## 테스트 오디오 준비

테스트 오디오는 저작권 및 개인정보 보호를 위해 저장소에 포함하지 않습니다.

지원 형식에 해당하는 오디오 파일을 직접 준비한 뒤 프로젝트 루트에 배치하거나, 실행할 때 해당 파일의 경로를 입력합니다.

예를 들어 프로젝트 루트에 `sample.m4a`를 배치하면 다음과 같은 구조가 됩니다.

```text
audio-transcriber/
├── sample.m4a
├── src/
├── docs/
└── README.md
```

직접 녹음했거나 사용 권한이 명확한 오디오 파일을 사용하세요.

## 실행 방법

프로젝트 루트에서 전사할 오디오 파일의 경로를 입력하여 실행합니다.

```bash
python src/main.py sample.m4a
```

`sample.m4a`는 사용자가 전사하려는 실제 오디오 파일의 경로입니다. 위 명령은 `sample.m4a`가 프로젝트 루트에 있는 경우의 예시입니다.

파일 경로에 공백이 있는 경우 전체 경로를 따옴표로 감쌉니다.

Windows 예시:

```bat
python src/main.py "C:\Users\user\Desktop\test audio.m4a"
```

macOS/Linux 예시:

```bash
python src/main.py "/home/user/test audio.m4a"
```

## 출력 파일

생성된 결과는 프로젝트 루트의 `outputs/` 폴더에 저장됩니다.

```text
outputs/
├── sample.txt
├── sample.srt
└── sample.json
```

| 파일 | 내용 |
| --- | --- |
| `sample.txt` | 인식된 각 발화의 텍스트를 한 줄씩 저장 |
| `sample.srt` | 각 발화 구간의 시작·종료 시각과 인식 텍스트를 SRT 자막 형식으로 저장 |
| `sample.json` | 작업 ID, 처리 상태, 발화 텍스트와 시간 정보 등이 포함된 완료 응답 전체를 JSON 형식으로 저장 |

SRT는 자막 번호, 표시 시간, 자막 텍스트를 저장하는 자막 파일 형식입니다.

SRT의 종료 시각은 다음과 같이 계산합니다.

```text
종료 시각 = start_at + duration
```

`start_at`은 발화가 시작된 시각이고, `duration`은 해당 발화가 지속된 시간입니다. 두 값의 단위는 밀리초입니다.

동일한 이름의 입력 파일을 다시 실행하면 기존 결과 파일을 덮어씁니다.

## 실행 예시

실행 명령:

```bash
python src/main.py sample.m4a
```

정상 실행 예시:

```text
[1/4] 입력 파일을 확인합니다.
      입력 파일: sample.m4a
[2/4] RTZR API 인증을 진행합니다.
      인증에 성공했습니다.
[3/4] 오디오 전사 작업을 요청합니다.
      요청이 접수되었습니다. 5초 간격으로 상태를 확인합니다.
      전사 처리 중... (상태 확인 1회)
[4/4] 전사가 완료되었습니다. 결과 파일을 저장합니다.

생성된 파일:
- TXT : ...\outputs\sample.txt
- SRT : ...\outputs\sample.srt
- JSON: ...\outputs\sample.json
```

짧은 오디오 파일은 첫 번째 상태 조회에서 이미 완료되어 `전사 처리 중` 메시지가 표시되지 않을 수도 있습니다.

## 오류 처리

프로그램은 다음 상황을 검사하고 오류 메시지를 출력합니다.

| 상황 | 처리 |
| --- | --- |
| 오디오 경로 미입력 | CLI 사용법 출력 |
| 존재하지 않는 파일 | 입력 파일을 찾을 수 없다는 오류 출력 |
| 지원하지 않는 확장자 | 지원 형식 목록 출력 |
| 0바이트 파일 | 입력 오디오 파일이 비어 있다는 오류 출력 |
| 2GB 초과 파일 | 파일 크기 제한 오류 출력 |
| `.env` 또는 인증정보 누락 | 환경변수 설정 오류 출력 |
| 인증 실패 | HTTP 상태와 RTZR 오류 메시지 출력 |
| 네트워크 오류 | 요청 단계에 맞는 네트워크 오류 출력 |
| 전사 상태 `failed` | RTZR 오류 코드와 메시지 출력 |
| 알 수 없는 상태 | 예상하지 못한 상태값 오류 출력 |
| 출력 파일 저장 실패 | 저장 대상 형식별 오류 출력 |

자세한 해결 방법은 [문제 해결 가이드](docs/troubleshooting.md)를 참고하세요.

## 보안 주의사항

- `RTZR_CLIENT_SECRET`은 로컬 `.env`에만 저장하고 절대 공개하지 않습니다.
- `RTZR_CLIENT_ID`도 Public 저장소에는 기록하지 않습니다.
- `.env`, `.venv/`, 로컬 오디오, 생성된 출력 파일은 `.gitignore`로 제외합니다.
- `.env.example`에는 실제 값이 아닌 예시 값만 작성합니다.
- 전사 결과에는 음성에서 인식된 개인정보가 포함될 수 있으므로 공개 저장소에 업로드하지 마세요.
- 테스트에는 직접 녹음했거나 사용 권한이 명확한 오디오만 사용하세요.

## 제한사항

- 파일 기반 일반 STT만 지원하며 실시간 스트리밍 STT는 지원하지 않습니다.
- 한 번 실행할 때 하나의 오디오 파일만 처리합니다.
- 기본 설정은 한국어 `sommers` 모델과 `GENERAL` 도메인으로 고정되어 있습니다.
- 동일한 이름의 입력 파일을 다시 실행하면 기존 결과 파일이 덮어써집니다.

## 관련 문서

- [API 처리 흐름](docs/api-flow.md)
- [문제 해결 가이드](docs/troubleshooting.md)

## 참고 자료

- [RTZR STT OpenAPI 시작하기](https://developers.rtzr.ai/docs/)
- [RTZR 인증 가이드](https://developers.rtzr.ai/docs/authentications/)
- [RTZR 일반 STT](https://developers.rtzr.ai/docs/stt-file/)