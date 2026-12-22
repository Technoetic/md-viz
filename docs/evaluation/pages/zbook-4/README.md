# zbook-tools — ZBook 로컬 AI 플러그인 마켓플레이스

HP ZBook에 이미 설치한 로컬 AI 서버(llama.cpp Vulkan + Qwen GGUF)를 **Claude Code와 Codex에서 켜고, 실제로 답하는지 검사하는** 플러그인입니다.

<!-- md-viz:start:overview -->
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/readme/overview-dark.svg">
  <img src="docs/readme/overview.svg" width="640" alt="Claude Code 또는 Codex에서 zbook-llm 플러그인의 스킬 세 개를 부른다. llm-up은 llama-server를 켜고, llm-check는 llama-server가 답하는지 검사하고, vgm-check는 HP BIOS의 GPU 메모리가 16GB인지 확인한다. llama-server는 먼저 설치되어 있어야 한다.">
</picture>
<!-- md-viz:end:overview -->

> [!IMPORTANT]
> 이 플러그인은 AI 서버와 모델을 설치하지 않습니다. 따로 전달되는 **로컬 AI 설치 패키지**의 「2. 설치.bat」을 먼저 실행해야 합니다. 자세한 조건은 [전제 조건](#전제-조건)에 있습니다.

## 시작하기

1. 사용하는 앱에 플러그인을 설치합니다. [Claude Code](#설치-claude-code) · [Codex](#설치-codex)
2. Claude Code는 재시작하고, Codex는 **새 대화**를 엽니다.
3. 서버를 켭니다. 이미 정상 가동 중이면 그대로 사용합니다. 기동이 끝나면 검사까지 이어서 합니다.

   Claude Code:

   ```text
   /zbook-llm:llm-up
   ```

   Codex:

   ```text
   $zbook-llm:llm-up
   ```

모델 로딩은 약 2분 걸릴 수 있습니다. 검사 결과가 `PASS`이면 사용할 수 있습니다. 실패하면 [문제가 생기면](#문제가-생기면)을 보세요.

### 설치 (Claude Code)

Claude Code 입력창에 한 줄씩 넣습니다.

```text
/plugin marketplace add Technoetic/zbook-llm-plugin
```

```text
/plugin install zbook-llm@zbook-tools
```

### 설치 (Codex)

Windows PowerShell에서 실행합니다. Codex CLI **0.150.1**로 검증했습니다.

```powershell
codex.cmd plugin marketplace add Technoetic/zbook-llm-plugin
codex.cmd plugin add zbook-llm@zbook-tools
codex.cmd plugin list --json
```

`codex.cmd`는 PowerShell 실행 정책이 `codex.ps1` 래퍼를 차단하는 경우에도 같은 CLI를 실행합니다. 기존 대화에는 새 스킬 목록이 자동 반영되지 않을 수 있습니다.

<details>
<summary>Codex 플러그인 업데이트 명령</summary>

```powershell
codex.cmd plugin marketplace upgrade zbook-tools
codex.cmd plugin add zbook-llm@zbook-tools
```

</details>

<details>
<summary>GitHub 대신 로컬 폴더에서 설치</summary>

- Claude Code: `/plugin marketplace add <이 폴더 경로>`. 폴더를 지우면 플러그인도 깨지므로, 지워지지 않을 위치에 두세요.
- Codex: `codex.cmd plugin marketplace add <저장소 폴더>`. 원격 배포본과 같은 `zbook-tools` 이름을 쓰므로 현재 등록 원본을 `codex.cmd plugin marketplace list --json`으로 확인하고 선택하세요.

로컬 수정본은 원격에 배포하기 전까지 이 방법으로 사용합니다.

</details>

## 플러그인

### zbook-llm

아래 이름 앞에 Claude Code에서는 `/zbook-llm:`, Codex에서는 `$zbook-llm:`을 붙입니다. "로컬 LLM 상태를 확인해 줘"처럼 말로 요청해도 됩니다.

| 스킬 | 하는 일 | 하지 않는 일 |
|---|---|---|
| `llm-up` | 서버를 켜고 검사까지 실행 | 가동 중인 서버의 종료·재시작·중복 기동, 모델 다운로드, `models\default.txt` 덮어쓰기 |
| `llm-check` | 준비 상태 → API·인증 → 실추론을 차례로 검사 | 서버 자동 기동 |
| `vgm-check` | GPU 메모리가 16GB인지 확인하고, 설치 RAM과 Windows에서 보이는 RAM을 구분해 출력 | BIOS 변경, 재부팅 |

- 포트를 바꿨다면 요청에 함께 적으세요. 예: `$zbook-llm:llm-check 포트 18080`
- `vgm-32gb`는 GPU 메모리 16GB 유지 정책에 따라 0.5.0에서 제거됐습니다. GPU 설정 조회는 `vgm-check`를 쓰세요.

## 전제 조건

- **로컬 AI 설치 패키지**(별도 전달)로 만든 `<드라이브>:\LLM` 폴더. llama-server 런타임과 모델(GGUF)이 들어 있고, 포트 `8080`과 키 `ns-local`을 씁니다.
- Windows PowerShell 5.1.
- `vgm-check`에는 HP BIOS WMI 제공자가 필요합니다. 조회 불가와 16GB 불일치를 성공으로 처리하지 않습니다.

설치 패키지 없이 실행하면 `llm-check`는 종료코드 1(서버 미가동)로 끝나고, `llm-up`은 `[중단] 설치 폴더(<드라이브>:\LLM)를 찾지 못했다.`라고 안내합니다.

## 모델 선택과 측정 범위

한국어 문서에서 정해진 항목을 뽑는 작업은 정확도가 우선이면 `Qwen3.5-9B-Q8_0`, 속도가 우선이면 `Qwen3.5-4B-Q8_0`을 권합니다.

<!-- md-viz:start:models -->
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/readme/models-dark.svg">
  <img src="docs/readme/models.svg" width="640" alt="9B는 더 정확하고 4B는 더 빨리 답한다. 모든 값을 맞힌 문서는 36건 중 4B 27건, 9B 32건. 요청 하나의 지연 중앙값은 4B 1.58초, 9B 2.84초.">
</picture>
<!-- md-viz:end:models -->

정답 수(4B 75.0%, 9B 88.9%)는 두 회차에서 같았습니다. 지연 중앙값의 원래 값은 1.5767초와 2.8379초입니다. 따로 시험한 합성 요약 6건에서는 우열이 섞였습니다.

> [!WARNING]
> 두 모델 모두 값을 빠뜨리거나 원문에 없는 값을 넣은 사례가 있습니다. 업무에 반영하기 전에 원문과 대조하고 사람이 확인하세요.

### 서버를 켤 때 모델을 고르는 순서

정상 가동 중인 서버가 있으면 그 서버의 모델을 그대로 씁니다. 새로 켤 때는 다음 중 먼저 찾은 것을 씁니다.

1. `models\default.txt`가 지정한 GGUF 파일. 경로 없이 파일명만 적혀 있고, 그 파일이 실제로 있어야 합니다.
2. `Qwen3.5-9B-Q8_0.gguf`
3. `Qwen3.5-4B-Q8_0.gguf`
4. 가장 작은 GGUF 파일. 보조 파일 `mmproj*.gguf`는 제외합니다.

사용할 모델이 없으면 중단합니다.

<details>
<summary>측정 조건은 일반 기동 설정과 다릅니다 (1슬롯 측정, 4슬롯 기동)</summary>

| 설정 | 측정 | 일반 기동 |
|---|---|---|
| 슬롯 × 컨텍스트 | 1 × 8192 | 4 × 8192 (총 32768) |
| temperature | 요청마다 0 | 서버 기본값 0.8 |
| 요청 설정 | thinking=false, JSON 스키마 | 요청에서 직접 지정 |

기동·인증·산술 검사의 PASS는 업무 정확도나 동시 장문 처리 성능을 뜻하지 않습니다. 35B 모델의 16GB 적재·성능은 측정하지 않았습니다.

</details>

모델 지정 명령, 다운로드 출처와 해시, 요청 설정, 측정의 한계는 [16GB 모델 운영 정책](https://github.com/Technoetic/zbook-llm-plugin/blob/010d5e8618e59341fc82c63f836504f152c53da8/plugins/zbook-llm/docs/model-policy-16gb.md)에 있습니다.

## 문제가 생기면

`llm-check`는 검사 셋을 차례로 하고, 실패한 곳에서 멈춥니다.

| 종료코드 | 뜻 | 확인한 것 |
|--:|---|---|
| `0` | PASS | 아래 셋을 모두 통과 |
| `1` | 서버 준비 안 됨 | `/health`가 `ok`인지 |
| `2` | API·인증 불일치 | 올바른 키는 허용하고, 키가 없거나 틀리면 거부하는지 |
| `3` | 추론 실패 | `1+1`에 `2`로 답하고 정상 종료하는지. 오답·빈 응답·잘림은 실패 |

- 종료코드가 `1`이면 `llm-up`으로 서버를 켜세요. 로딩 중이면 기다린 뒤 다시 검사합니다.
- 서버 로그는 `<드라이브>:\LLM\logs\server.log`입니다. 로그가 만들어지기 전에 서버가 종료되면 종료코드만 표시될 수 있습니다. 이전 버전의 `server-error.txt`는 갱신하지 않으므로 현재 오류의 근거로 쓰지 마세요.
- 해결이 안 되면 화면 출력을 그대로 복사해 배포자에게 보내 주세요.

`ns-local`은 공개된 로컬 설정값이고, 서버는 `127.0.0.1`에만 바인딩합니다. 검사 성공은 키 적용과 API 동작을 뜻하며 실행 파일의 신원을 보증하지 않습니다.

## 공통 실행부와 직접 실행

플러그인 없이 저장소 루트에서 스크립트를 바로 실행할 수 있습니다.

```powershell
# 서버 기동
powershell.exe -NoProfile -NonInteractive -ExecutionPolicy Bypass -File .\plugins\zbook-llm\scripts\llm-up.ps1
# 서버 검사
powershell.exe -NoProfile -NonInteractive -ExecutionPolicy Bypass -File .\plugins\zbook-llm\scripts\llm-check.ps1
# GPU 메모리 설정 확인
powershell.exe -NoProfile -NonInteractive -ExecutionPolicy Bypass -File .\plugins\zbook-llm\scripts\vgm-check.ps1
```

`llm-up.ps1`과 `llm-check.ps1`은 `-Port 18080`처럼 포트를 지정할 수 있습니다. 직접 실행한 `llm-up.ps1`은 실추론을 검사하지 않으므로, 같은 포트로 `llm-check.ps1`까지 통과해야 사용할 수 있는 상태입니다.

<details>
<summary>저장소 구조: 두 앱이 지침과 스크립트를 한 벌만 공유합니다</summary>

| 경로 | 내용 |
|---|---|
| `plugins/zbook-llm/skills/` | 두 앱이 함께 쓰는 스킬 지침 |
| `plugins/zbook-llm/scripts/` | 두 앱이 함께 쓰는 PowerShell 실행부 |
| `.claude-plugin/`, `plugins/zbook-llm/.claude-plugin/` | Claude Code 등록 정보 |
| `.agents/plugins/marketplace.json`, `plugins/zbook-llm/.codex-plugin/plugin.json` | Codex 등록 정보 |

스킬은 설치된 자신의 경로에서 공유 스크립트를 찾아 실행하므로 작업 폴더나 Claude 전용 경로 변수에 의존하지 않습니다. 이 구조는 0.4.0부터입니다.

0.3.x까지의 `commands/` 지침은 같은 이름의 `skills/`로 옮겼습니다. Codex에서 `source-command-*`로 중복 변환되는 문제를 막기 위해서입니다. 참고: [Claude Code 스킬 문서](https://code.claude.com/docs/en/skills), [OpenAI 플러그인 변환 안내](https://developers.openai.com/plugins/guides/submit-claude-plugin).

서버는 출력 리디렉션 없이 숨김 창으로 백그라운드 기동하고, 진단 기록은 서버의 `--log-file`로 남깁니다. 출력을 수집하는 호출자가 서버 종료까지 기다리는 문제를 피하기 위해서입니다.

</details>

## 개발 검증

Windows와 Python 3에서 저장소 루트에서 실행합니다. 별도 Python 패키지는 필요하지 않습니다.

```powershell
python -m unittest discover -s tests -v
```

테스트는 실제 LLM을 시작·종료하거나 BIOS를 변경하지 않습니다. 실제 모델 로딩·Vulkan 동작과 새 대화의 사용 경험은 설치된 장비에서 따로 확인해야 합니다.

<details>
<summary>테스트가 검사하는 범위 (Codex CLI가 없으면 연동 검사만 생략)</summary>

- HTTP·프로세스·BIOS 조회를 모의하고, 인자 전달은 무해한 보조 실행 파일로 확인합니다.
- 무해한 백그라운드 자식 프로세스가 계속 실행되는 동안 출력 수집을 마친 호출자가 반환하는지 검사합니다. 임시 폴더 정리는 프로세스의 실제 종료를 기다립니다.
- Codex CLI가 있으면 별도 `CODEX_HOME`과 공백·한글이 포함된 임시 설치 경로에서 실제 플러그인 설치와 `skills/list`를 검사합니다. 사용자 설치 설정이나 API 자격증명을 사용하지 않으며 모델 API 요청도 보내지 않습니다.

</details>
