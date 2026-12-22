# zbook-tools — ZBook 로컬 AI 플러그인 마켓플레이스

ZBook에 설치한 로컬 AI 서버(llama.cpp Vulkan + Qwen GGUF)를 **Claude Code와 Codex에서 명령 하나로 켜고 점검하는** 플러그인입니다. 같은 기종 ZBook에 같은 로컬 AI 스택을 깔아 둔 사람을 위한 저장소입니다.

> [!IMPORTANT]
> 서버와 모델은 들어 있지 않습니다. 따로 전달되는 **로컬 AI 설치 패키지**로 `<드라이브>:\LLM`을 먼저 만들어야 합니다.

<!-- md-viz:start:skills -->
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/skills-dark.svg">
  <img src="docs/skills.svg" width="640" alt="세 명령이 ZBook에서 하는 일. llm-up은 설치된 모델 중 Qwen3.5-9B를 먼저 골라 127.0.0.1:8080에 서버를 켠다. llm-check는 서버 준비, 틀린 키 거부, 1+1의 답 2를 확인하면 PASS를 낸다. vgm-check는 BIOS의 GPU 메모리 16GB, 설치 RAM 64GiB, Windows에서 보이는 RAM 47.78GiB를 읽는다">
</picture>
<!-- md-viz:end:skills -->

메모리 수치는 HP ZBook Ultra G1a에서 2026-09-05에 확인한 값입니다. Codex에서는 명령의 `/` 대신 `$`를 씁니다.

[시작하기](#시작하기) · [명령](#플러그인) · [모델 선택](#모델-선택과-측정-범위) · [문제 해결](#문제가-생기면) · [업데이트](#설치-codex) · [직접 실행](#공통-실행부와-직접-실행) · [개발](#개발-검증)

## 시작하기

1. 설치 패키지의 「2. 설치.bat」을 실행해 서버와 모델을 준비합니다. 이미 `<드라이브>:\LLM`이 있으면 건너뜁니다.

2. 쓰는 도구에 플러그인을 설치합니다.

   **Claude Code** — 대화 입력창에 한 줄씩 입력합니다.

   ```
   /plugin marketplace add Technoetic/zbook-llm-plugin
   /plugin install zbook-llm@zbook-tools
   ```

   **Codex** — Windows PowerShell에서 실행합니다.

   ```powershell
   codex.cmd plugin marketplace add Technoetic/zbook-llm-plugin
   codex.cmd plugin add zbook-llm@zbook-tools
   ```

3. Claude Code는 재시작하고, Codex는 **새 대화**를 엽니다. 기존 Codex 대화에는 새 스킬이 보이지 않을 수 있습니다.

4. 서버를 켭니다. 모델을 읽는 데 약 2분 걸릴 수 있고, 켠 뒤 검증까지 이어서 합니다.

   ```
   /zbook-llm:llm-up
   ```

   Codex에서는 `$zbook-llm:llm-up`입니다. 검증 스크립트가 아래처럼 `PASS`를 내면 끝입니다.

   ```text
   [llm-check] PASS — 연동 정상 · http://127.0.0.1:8080 · <모델 파일명> · enable_thinking=false 정답 확인
   ```

## 플러그인

| 하고 싶은 일 | 입력 (Codex는 `/` 대신 `$`) |
|---|---|
| 서버 켜기. 이미 정상 가동 중이면 그대로 둠 | `/zbook-llm:llm-up` |
| 서버가 답하는지 확인. 꺼져 있어도 켜지 않음 | `/zbook-llm:llm-check` |
| GPU 메모리가 16GB인지 확인 | `/zbook-llm:vgm-check` |
| 다른 포트의 서버 확인 | `/zbook-llm:llm-check 포트 18080` |
| 9B와 4B 중 고르기 | [모델 선택](#모델-선택과-측정-범위) |
| 실패 원인 찾기 | [종료코드 표](#문제가-생기면) |

"로컬 LLM 상태를 확인해 줘"처럼 말로 요청해도 됩니다. 아래에서는 `llm-up`처럼 줄여 씁니다.

GPU 메모리는 **16GB 유지**가 운영 기준입니다. BIOS 변경·재부팅 기능은 없습니다.

## 전제 조건

| 필요한 것 | 내용 |
|---|---|
| 로컬 AI 스택 | `<드라이브>:\LLM`의 llama-server와 GGUF 모델, 포트 `8080`, 키 `ns-local` |
| Windows PowerShell | 5.1 |
| `vgm-check`용 | HP BIOS WMI 제공자. 조회하지 못하거나 16GB가 아니면 성공으로 처리하지 않음 |
| Codex를 쓴다면 | Codex CLI **0.150.1**로 검증 |

## 모델 선택과 측정 범위

**한국어 구조화 추출에서 정확도가 우선이면 Qwen3.5-9B-Q8_0, 속도가 우선이면 Qwen3.5-4B-Q8_0**입니다.

<!-- md-viz:start:models -->
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/models-dark.svg">
  <img src="docs/models.svg" width="640" alt="9B는 36건 중 5건을 더 맞히고, 4B는 더 빨리 답한다. 문서 전체를 맞힌 건수, 4B: 27/36 (75.0%); 문서 전체를 맞힌 건수, 9B: 32/36 (88.9%); 요청 지연 중앙값, 4B: 1.5767초; 요청 지연 중앙값, 9B: 2.8379초">
</picture>
<!-- md-viz:end:models -->

> [!WARNING]
> 두 모델 모두 누락과 원문에 없는 값이 남습니다. 업무에 반영하기 전에 원문과 대조하고 사용자가 확인하세요.

`llm-up`이 모델을 고르는 순서는 다음과 같습니다.

1. 정상 가동 중인 서버가 있으면 그 모델을 그대로 씁니다.
2. `models\default.txt`에 적힌 GGUF 파일이 있으면 그 모델로 켭니다. 4B 지정도 유지합니다.
3. 지정이 없거나 유효하지 않으면 `Qwen3.5-9B-Q8_0.gguf` → `Qwen3.5-4B-Q8_0.gguf` 순서로 찾습니다.
4. 둘 다 없으면 가장 작은 GGUF를 씁니다. 보조 파일 `mmproj*.gguf`는 제외하고, 쓸 모델이 없으면 중단합니다.

모델 파일을 내려받거나 `default.txt`를 덮어쓰지 않습니다. 기본 모델을 바꾸는 PowerShell, 9B 파일의 출처·해시, 요청 설정은 [16GB 모델 운영 정책](https://github.com/Technoetic/zbook-llm-plugin/blob/010d5e8618e59341fc82c63f836504f152c53da8/plugins/zbook-llm/docs/model-policy-16gb.md)에 있습니다.

<details>
<summary>측정 조건과 한계: 합성 자료, 1슬롯 결과이며 일반 기동은 4슬롯</summary>

| 항목 | 측정할 때 | 일반 기동 |
|---|---|---|
| 슬롯 × 컨텍스트 | 1 × 8192 | 4 × 8192 (총 32768) |
| temperature | 요청별 0 | 서버 기본 **0.8** |
| 그 밖의 설정 | thinking=false, JSON 스키마 | 요청에서 지정 |

- 정답 수는 두 회차에서 같았습니다.
- 실제 Excel·메일이나 사람이 정답을 매긴 업무 자료의 결과가 아닙니다.
- 6건의 합성 요약에서는 두 모델의 우열이 섞였습니다.
- 35B 모델의 16GB 적재·성능은 미측정입니다.
- 기동·인증·산술 검증 `PASS`가 업무 정확도나 동시 장문 처리 성능을 뜻하지 않습니다.

</details>

## 문제가 생기면

`llm-check`의 종료코드:

| 코드 | 뜻 | 할 일 |
|---|---|---|
| `0` | PASS | 그대로 사용 |
| `1` | 서버가 준비되지 않음 | 꺼져 있으면 `llm-up`, 로딩 중이면 기다린 뒤 다시 확인 |
| `2` | API·인증 불일치 | 서버의 API 키 설정(`ns-local`) 확인 |
| `3` | 추론 실패(오답·빈 응답·잘림 포함) | 출력의 오류와 서버 로그 확인 |

`vgm-check`는 `0` 16GB 확인 / `1` 16GB가 아님 / `2` 조회 불가입니다. 두 검사 모두 서버와 설정을 바꾸지 않습니다.

- **`[중단] 설치 폴더(<드라이브>:\LLM)를 찾지 못했다`**: 설치 패키지의 「2. 설치.bat」을 먼저 실행하세요.
- **서버 로그**: `<드라이브>:\LLM\logs\server.log`. 로그가 만들어지기 전에 서버가 종료되면 종료코드만 표시될 수 있습니다. 이전 버전의 `server-error.txt`는 갱신되지 않으니 보지 마세요.
- **해결이 안 되면** 화면 출력을 그대로 복사해 배포자에게 보내 주세요.

`ns-local`은 공개된 로컬 설정값이고 서버는 `127.0.0.1`에만 바인딩합니다. 검증 성공은 키 적용과 API 동작을 뜻하며, 실행 파일의 신원을 보증하지 않습니다.

## 설치 (Codex)

처음 설치하는 명령은 [시작하기](#시작하기)에 있습니다. 업데이트와 설치 확인은 다음과 같습니다.

```powershell
codex.cmd plugin marketplace upgrade zbook-tools
codex.cmd plugin add zbook-llm@zbook-tools
codex.cmd plugin list --json
```

`codex.cmd`는 PowerShell 실행 정책이 `codex.ps1` 래퍼를 차단해도 같은 CLI를 실행합니다.

로컬 개발본은 `codex.cmd plugin marketplace add <저장소 폴더>`로 등록합니다. 원격 배포본과 같은 `zbook-tools` 이름을 쓰므로 `codex.cmd plugin marketplace list --json`으로 현재 등록 원본을 확인하고 선택하세요.

## 설치 (Claude Code)

로컬 수정본은 `/plugin marketplace add <이 폴더 경로>`로 등록합니다. 폴더를 지우면 플러그인도 깨지므로 지워지지 않을 위치에 두세요.

`vgm-32gb`는 0.5.0에서 제거됐습니다(GPU 16GB 유지 정책). GPU 설정 조회는 `vgm-check`를 쓰세요.

## 공통 실행부와 직접 실행

플러그인 없이 저장소 루트에서 직접 실행할 수 있습니다.

```powershell
powershell.exe -NoProfile -NonInteractive -ExecutionPolicy Bypass -File .\plugins\zbook-llm\scripts\llm-check.ps1
powershell.exe -NoProfile -NonInteractive -ExecutionPolicy Bypass -File .\plugins\zbook-llm\scripts\vgm-check.ps1
# 서버 기동이 필요할 때
powershell.exe -NoProfile -NonInteractive -ExecutionPolicy Bypass -File .\plugins\zbook-llm\scripts\llm-up.ps1
```

`llm-check.ps1`과 `llm-up.ps1`은 `-Port 18080`처럼 포트를 지정할 수 있습니다. 직접 켰다면 같은 포트로 `llm-check.ps1`까지 통과해야 추론을 쓸 수 있는 상태입니다.

<details>
<summary>저장소 구조와 설계 이유: 0.4.0부터 두 클라이언트가 같은 스킬과 스크립트를 공유</summary>

| 위치 | 내용 |
|---|---|
| `.claude-plugin/` | Claude Code 설치 등록 정보 |
| `.agents/plugins/marketplace.json`, 플러그인 내부 `.codex-plugin/plugin.json` | Codex 설치 등록 정보 |
| `plugins/zbook-llm/skills/` | 두 클라이언트가 함께 쓰는 지침 |
| `plugins/zbook-llm/scripts/` | 두 클라이언트가 함께 쓰는 PowerShell 실행부 |

- 스킬은 설치된 자신의 경로에서 공유 스크립트를 찾으므로 작업 폴더나 Claude 전용 경로 변수에 의존하지 않습니다.
- 0.3.x까지의 `commands/` 지침은 같은 이름의 표준 `skills/`로 옮겼습니다. Codex에서 `source-command-*`로 중복 변환되는 문제를 막습니다. 참고: [Claude Code 스킬 문서](https://code.claude.com/docs/en/skills), [OpenAI 플러그인 변환 안내](https://developers.openai.com/plugins/guides/submit-claude-plugin).
- 서버는 출력 리디렉션 없이 숨김 창으로 백그라운드 기동합니다. 호출자가 출력을 수집할 때 서버 종료까지 기다리는 문제를 피하고, 진단 기록은 서버의 `--log-file`로 남깁니다.

</details>

## 개발 검증

Windows와 Python 3에서 저장소 루트에서 실행합니다. 별도 Python 패키지는 필요하지 않습니다.

```powershell
python -m unittest discover -s tests -v
```

실제 LLM 시작·종료, BIOS 변경, 모델 API 요청은 하지 않습니다. 실제 모델 로딩·Vulkan 동작과 새 대화의 사용 경험은 설치된 장비에서 별도로 확인해야 합니다.

<details>
<summary>테스트가 검사하는 것: 모의 HTTP·프로세스·BIOS, Codex CLI가 있으면 실제 플러그인 설치까지</summary>

- HTTP·프로세스·BIOS 조회는 모의하고, 인자 전달은 무해한 보조 실행 파일로 확인합니다.
- 무해한 백그라운드 자식 프로세스가 계속 실행되는 동안 출력 수집을 마친 호출자가 반환하는지 검사합니다. 임시 폴더 정리는 프로세스의 실제 종료를 기다립니다.
- Codex CLI가 있으면 별도 `CODEX_HOME`과 공백·한글이 포함된 임시 설치 경로에서 실제 플러그인 설치와 `skills/list`를 검사합니다. 사용자 설치 설정이나 API 자격증명을 사용하지 않습니다. CLI가 없으면 이 연동 검사만 건너뜁니다.

</details>
