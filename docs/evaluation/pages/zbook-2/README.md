# zbook-tools — ZBook 로컬 AI 플러그인 마켓플레이스

HP ZBook에 설치해 둔 로컬 AI 서버(llama.cpp Vulkan + Qwen GGUF)를 **Claude Code**와 **Codex**에서 켜고 검증하는 `zbook-llm` 플러그인의 저장소입니다.

<!-- md-viz:start:overview -->
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/readme/overview-dark.svg">
  <img src="docs/readme/overview.svg" width="640" alt="Claude Code와 Codex가 zbook-llm 플러그인의 명령 3개를 함께 씁니다. llm-up은 llama-server를 켜고, llm-check는 답을 받아 검증하고, vgm-check는 HP BIOS의 GPU 메모리 설정을 읽기만 합니다. llama-server는 별도 패키지로 먼저 설치하며 127.0.0.1:8080에서 Qwen 모델을 실행합니다.">
</picture>
<!-- md-viz:end:overview -->

> [!IMPORTANT]
> 플러그인은 AI 서버와 모델을 설치하지 않습니다. 따로 전달되는 **로컬 AI 설치 패키지**의 「2. 설치.bat」을 먼저 실행하세요. 나머지 조건은 [전제 조건](#전제-조건)에 있습니다.

## 설치 (Claude Code)

1. 마켓플레이스를 등록합니다.

   ```text
   /plugin marketplace add Technoetic/zbook-llm-plugin
   ```

2. 플러그인을 설치하고 Claude Code를 재시작합니다.

   ```text
   /plugin install zbook-llm@zbook-tools
   ```

3. 서버를 켭니다. 이미 켜져 있으면 그대로 두며, 이어서 실제로 답하는지까지 검증합니다. `PASS`가 나오면 사용할 수 있습니다.

   ```text
   /zbook-llm:llm-up
   ```

4. 이후 상태만 다시 확인할 때는 검증만 실행합니다.

   ```text
   /zbook-llm:llm-check
   ```

## 설치 (Codex)

1. Windows PowerShell에서 등록하고 설치합니다. Codex CLI **0.150.1**로 검증했습니다.

   ```powershell
   codex.cmd plugin marketplace add Technoetic/zbook-llm-plugin
   codex.cmd plugin add zbook-llm@zbook-tools
   codex.cmd plugin list --json
   ```

2. **새 Codex 대화**를 엽니다. 기존 대화에는 새 스킬 목록이 자동 반영되지 않을 수 있습니다.
3. `$zbook-llm:llm-up`으로 서버를 켜고 검증합니다. 이후 상태만 다시 확인할 때는 `$zbook-llm:llm-check`를 사용합니다.

`codex.cmd`는 PowerShell 실행 정책이 `codex.ps1` 래퍼를 차단하는 경우에도 같은 CLI를 실행합니다.

<details>
<summary>Codex 플러그인을 업데이트하는 명령 2개</summary>

```powershell
codex.cmd plugin marketplace upgrade zbook-tools
codex.cmd plugin add zbook-llm@zbook-tools
```

</details>

<details>
<summary>로컬 폴더에서 설치하기 (개발본·수정본)</summary>

- Claude Code: `/plugin marketplace add <이 폴더 경로>`. 폴더를 지우면 플러그인도 깨지므로 지워지지 않을 위치에 두세요. 로컬 수정본은 원격 배포 전까지 이 방식으로 사용합니다.
- Codex: `codex.cmd plugin marketplace add <저장소 폴더>`. 원격 배포본과 같은 `zbook-tools` 이름을 쓰므로 현재 등록 원본을 `codex.cmd plugin marketplace list --json`으로 확인하고 선택하세요.

</details>

## 플러그인

### zbook-llm

Claude Code에서는 `/zbook-llm:`, Codex에서는 `$zbook-llm:`을 이름 앞에 붙입니다. 이 문서의 `/llm-up` 같은 짧은 이름도 같은 스킬을 뜻합니다.

| 명령 | 하는 일 | 하지 않는 일 |
|---|---|---|
| `llm-up` | 서버를 켜고 `llm-check`까지 실행 | 정상 가동 중인 서버의 재시작, 검사 실패 시 중복 기동, 모델 다운로드 |
| `llm-check` | 준비 상태 → API·인증 → 실추론 순서로 검증. 무인증·틀린 키를 거부하고 `1+1`에 `2`로 답한 뒤 정상 종료해야 `PASS` | 서버 기동·재시작 |
| `vgm-check` | GPU 메모리가 16GB인지 확인. 설치 RAM과 Windows에서 보이는 RAM을 구분하여 출력 | BIOS 변경, 재부팅 |

"로컬 LLM 상태를 확인해 줘"처럼 자연어로 요청해도 됩니다. 포트를 바꿨다면 함께 적으세요(예: `$zbook-llm:llm-check 포트 18080`).

## 전제 조건

- **같은 기종의 ZBook**: 측정과 확인에 쓴 장비는 HP ZBook Ultra G1a(설치 RAM 64GiB, GPU 메모리 16GB)입니다.
- **로컬 AI 스택**: `<드라이브>:\LLM`에 llama-server 런타임과 모델(GGUF), 포트 `8080`, 키 `ns-local`. 스택이 없으면 `/llm-check`는 종료코드 1로, `/llm-up`은 `[중단] 설치 폴더(<드라이브>:\LLM)를 찾지 못했다.`로 끝납니다.
- **Windows PowerShell 5.1**
- **HP BIOS WMI 제공자**: `vgm-check`에만 필요합니다. 조회 불가와 16GB 불일치는 성공으로 처리하지 않습니다.

## 모델 선택과 측정 범위

GPU 메모리는 **16GB를 유지**합니다. 이 조건에서 한국어 구조화 추출의 정확도가 우선이면 `Qwen3.5-9B-Q8_0`, 속도가 우선이면 `Qwen3.5-4B-Q8_0`을 고르세요.

<!-- md-viz:start:models -->
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/readme/models-dark.svg">
  <img src="docs/readme/models.svg" width="640" alt="9B는 더 정확하고 4B는 더 빠릅니다. 합성 한국어 문서 36건 중 모든 값이 맞은 문서는 4B 27건, 9B 32건이고, 요청 하나에 걸린 시간의 중앙값은 4B 1.58초, 9B 2.84초입니다.">
</picture>
<!-- md-viz:end:models -->

> [!WARNING]
> 두 모델 모두 값을 누락하거나 원문에 없는 값을 넣은 사례가 있습니다. 업무에 반영하기 전에 원문과 대조하고 사용자가 확인하세요.

실제 Excel·메일이나 사람이 정답을 매긴 업무 자료의 결과가 아닙니다. 합성 요약 6건에서는 두 모델의 우열이 섞였고, 35B 모델의 16GB 적재·성능은 측정하지 않았습니다.

<details>
<summary>측정 조건은 일반 기동 설정과 다릅니다 (1슬롯 / 4슬롯)</summary>

| 설정 | 위 측정 | 일반 기동 |
|---|---|---|
| 슬롯 × 컨텍스트 | 1 × 8192 | 4 × 8192 (총 32768) |
| temperature | 요청마다 0 | 서버 기본값 0.8 |
| 요청별 추가 설정 | thinking=false, JSON 스키마 | 없음 |

모델별로 36건을 2회 측정했고 정답 수는 두 회차에서 같았습니다. 기동·인증·산술 검증의 `PASS`가 업무 정확도나 동시 장문 처리 성능을 뜻하지는 않습니다.

</details>

`/llm-up`은 다음 순서로 모델을 정합니다.

1. 정상 가동 중인 서버가 있으면 그 모델을 그대로 사용합니다.
2. 새로 켤 때는 `models\default.txt`에 적힌 GGUF 파일을 사용합니다. 파일명만 적고, 그 파일이 `models` 폴더에 있어야 합니다.
3. 지정이 없거나 유효하지 않으면 설치된 `Qwen3.5-9B-Q8_0.gguf`, 그다음 `Qwen3.5-4B-Q8_0.gguf`를 찾습니다.
4. 둘 다 없으면 가장 작은 GGUF를 고릅니다. 보조 파일 `mmproj*.gguf`는 제외하며, 사용할 모델이 없으면 중단합니다.

모델 파일을 자동으로 내려받거나 `models\default.txt`를 덮어쓰지 않습니다. 모델을 지정하는 PowerShell, 다운로드 출처·해시, 요청 설정, 전체 측정값과 한계는 [16GB 모델 운영 정책](https://github.com/Technoetic/zbook-llm-plugin/blob/010d5e8618e59341fc82c63f836504f152c53da8/plugins/zbook-llm/docs/model-policy-16gb.md)에 있습니다.

## 문제가 생기면

`/llm-check`의 종료코드는 검증이 멈춘 단계를 알려 줍니다.

| 종료코드 | 뜻 | 다음에 할 일 |
|--:|---|---|
| `0` | `PASS` | 사용하면 됩니다 |
| `1` | 서버 준비 안 됨 | 꺼져 있으면 `/llm-up`, 로딩 중이면 기다린 뒤 다시 검증 |
| `2` | API·인증 불일치 | 서버의 API 키 설정 확인 |
| `3` | 추론 실패(오답·빈 응답·잘림 포함) | 서버 로그 확인 |

- 서버 로그는 `<드라이브>:\LLM\logs\server.log`입니다. 로그가 만들어지기 전에 서버가 종료되면 상세 원인 없이 종료코드만 표시될 수 있습니다. 이전 버전의 `server-error.txt`는 갱신되지 않으므로 현재 오류의 근거로 사용하지 마세요.
- `ns-local`은 공개된 로컬 설정값이며 서버는 `127.0.0.1`에만 바인딩합니다. 검증 성공이 실행 파일의 신원이나 업무 답변의 정확도를 보증하지는 않습니다.
- `vgm-32gb`는 0.5.0에서 제거됐습니다. GPU 설정 조회는 `vgm-check`를 쓰세요.
- 해결이 안 되면 화면 출력을 그대로 복사해 배포자에게 보내 주세요.

## 공통 실행부와 직접 실행

플러그인 없이 저장소 루트에서 직접 실행할 수도 있습니다.

```powershell
# 서버 기동이 필요할 때
powershell.exe -NoProfile -NonInteractive -ExecutionPolicy Bypass -File .\plugins\zbook-llm\scripts\llm-up.ps1
# 검증
powershell.exe -NoProfile -NonInteractive -ExecutionPolicy Bypass -File .\plugins\zbook-llm\scripts\llm-check.ps1
# GPU 메모리 설정 조회
powershell.exe -NoProfile -NonInteractive -ExecutionPolicy Bypass -File .\plugins\zbook-llm\scripts\vgm-check.ps1
```

`llm-up.ps1`과 `llm-check.ps1`은 `-Port 18080`처럼 포트를 지정할 수 있습니다. 기동 후 같은 포트로 `llm-check.ps1`까지 통과해야 추론을 사용할 수 있는 상태입니다.

<details>
<summary>저장소 구조: 지침과 스크립트는 한 벌, 등록 정보만 클라이언트별로 둡니다</summary>

| 위치 | 내용 |
|---|---|
| `plugins/zbook-llm/skills/` | 두 클라이언트가 함께 쓰는 지침 |
| `plugins/zbook-llm/scripts/` | 두 클라이언트가 함께 쓰는 PowerShell 실행부 |
| `.claude-plugin/` | Claude Code 등록 정보 |
| `.agents/plugins/marketplace.json`, 플러그인 안의 `.codex-plugin/plugin.json` | Codex 등록 정보 |

- 0.4.0부터 이 구조를 사용합니다. 스킬은 설치된 자신의 경로에서 공유 스크립트를 찾으므로 작업 폴더나 Claude 전용 경로 변수에 의존하지 않습니다.
- 0.3.x까지의 `commands/` 지침은 같은 이름의 표준 `skills/`로 옮겼습니다. Codex에서 `source-command-*`로 중복 변환되는 문제를 막으며, Claude Code의 명령 이름은 같습니다. 참고: [Claude Code 스킬 문서](https://code.claude.com/docs/en/skills), [OpenAI 플러그인 변환 안내](https://developers.openai.com/plugins/guides/submit-claude-plugin).
- 서버는 출력 리디렉션 없이 숨김 창으로 백그라운드 기동합니다. 출력을 수집하는 호출자가 서버 종료까지 기다리는 문제를 피하기 위해서이며, 진단 기록은 서버의 `--log-file`로 남깁니다.

</details>

## 개발 검증

Windows와 Python 3으로 저장소 루트에서 실행합니다. 별도 Python 패키지는 필요하지 않습니다.

```powershell
python -m unittest discover -s tests -v
```

테스트는 실제 LLM을 켜거나 끄지 않고 BIOS도 바꾸지 않습니다. 실제 모델 로딩·Vulkan 동작과 새 대화의 사용 경험은 설치된 장비에서 별도로 확인해야 합니다.

<details>
<summary>테스트가 검사하는 범위</summary>

- HTTP·프로세스·BIOS 조회는 모의하고, 인자 전달은 무해한 보조 실행 파일로 확인합니다.
- 무해한 백그라운드 자식 프로세스가 계속 실행되는 동안 출력 수집을 마친 호출자가 반환하는지 검사합니다. 임시 폴더 정리는 프로세스의 실제 종료를 기다립니다.
- Codex CLI가 있으면 별도 `CODEX_HOME`과 공백·한글이 포함된 임시 설치 경로에서 실제 플러그인 설치와 `skills/list`를 검사합니다. 사용자 설치 설정이나 API 자격증명을 사용하지 않으며 모델 API 요청도 보내지 않습니다. CLI가 없으면 이 검사만 건너뜁니다.

</details>
