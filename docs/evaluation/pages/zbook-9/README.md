# zbook-tools — ZBook 로컬 AI 플러그인 마켓플레이스

HP ZBook에 설치해 둔 로컬 AI 서버(llama.cpp Vulkan + Qwen GGUF)를 **Claude Code나 Codex 안에서 켜고 점검하는** 플러그인입니다. 같은 기종 ZBook에 같은 로컬 AI 스택을 깐 사용자를 위한 저장소입니다.

> [!IMPORTANT]
> 이 플러그인은 AI 서버와 모델을 설치하지 않습니다. 별도로 전달하는 **로컬 AI 설치 패키지**로 `<드라이브>:\LLM`을 먼저 만들어야 합니다.

<!-- md-viz:start:commands -->
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/commands-dark.svg">
  <img src="docs/images/commands.svg" width="640" alt="명령 세 개가 하는 일: llm-up, llm-check, vgm-check. llm-up은 models 폴더의 Qwen3.5-9B 모델로 서버를 127.0.0.1:8080에 켠다. llm-check는 상태, 키 거부, 1+1의 답 2를 모두 확인하면 PASS를 낸다. vgm-check는 BIOS의 GPU 메모리 설정이 16 GB이면 PASS를 내고 RAM 용량을 함께 보여 준다">
</picture>
<!-- md-viz:end:commands -->

Codex에서는 맨 앞의 `/`를 `$`로 바꿔 부릅니다(예: `$zbook-llm:llm-up`). RAM 수치는 HP ZBook Ultra G1a 한 대에서 읽은 값입니다.

[처음 시작하기](#처음-시작하기) · [명령 고르기](#플러그인) · [모델 선택](#모델-선택과-측정-범위) · [문제가 생기면](#문제가-생기면) · [직접 실행](#공통-실행부와-직접-실행)

## 처음 시작하기

1. 로컬 AI 설치 패키지의 「2. 설치.bat」을 실행합니다. 이미 설치했다면 건너뜁니다.
2. 플러그인을 설치합니다.

   **Claude Code** 입력창에서:

   ```
   /plugin marketplace add Technoetic/zbook-llm-plugin
   /plugin install zbook-llm@zbook-tools
   ```

   **Codex**는 Windows PowerShell에서:

   ```powershell
   codex.cmd plugin marketplace add Technoetic/zbook-llm-plugin
   codex.cmd plugin add zbook-llm@zbook-tools
   ```

3. Claude Code는 재시작하고, Codex는 **새 대화**를 엽니다.
4. `/zbook-llm:llm-up`으로 서버를 켭니다. 이어서 `/zbook-llm:llm-check`가 PASS를 내면 쓸 수 있습니다.

`llm-check`의 실제 출력입니다.

```console
[llm-check] 1/3 health: ok
[llm-check] 2/3 API·인증: Qwen3.5-9B-Q8_0.gguf (무인증·틀린 키 거부 확인)
[llm-check] 3/3 추론: '2' (1.9초, 27토큰)
[llm-check] PASS — 연동 정상 · http://127.0.0.1:8080 · Qwen3.5-9B-Q8_0.gguf · enable_thinking=false 정답 확인
```

## 플러그인

| 하고 싶은 일 | 쓰는 것 |
|---|---|
| 서버 켜기 | `llm-up` · [어떤 모델로 켜지나](#모델-선택과-측정-범위) |
| 서버가 제대로 답하는지 확인 | `llm-check` · [종료코드](#문제가-생기면) |
| GPU 메모리가 16GB인지 확인 | `vgm-check` · [종료코드](#문제가-생기면) |
| 기본 모델 바꾸기 | `models\default.txt` · [모델 지정 방법](https://github.com/Technoetic/zbook-llm-plugin/blob/010d5e8618e59341fc82c63f836504f152c53da8/plugins/zbook-llm/docs/model-policy-16gb.md#다음-기동에-사용할-모델-지정) |
| 플러그인 업데이트·로컬 설치 | [Codex](#설치-codex) · [Claude Code](#설치-claude-code) |
| 플러그인 없이 쓰기 | [PowerShell로 직접 실행](#공통-실행부와-직접-실행) |

"로컬 LLM 상태를 확인해 줘"처럼 말로 요청해도 됩니다. 포트를 바꿨다면 함께 적으세요(예: `$zbook-llm:llm-check 포트 18080`).

**자동으로 하지 않는 일**

- 정상 가동 중인 서버를 끄거나 재시작하지 않습니다. 준비·인증 검사에 실패해도 중복 기동하지 않습니다.
- `llm-check`는 서버를 켜지 않습니다. 꺼져 있으면 알려 주기만 합니다.
- 모델 파일을 내려받거나 `models\default.txt`를 덮어쓰지 않습니다.
- BIOS를 바꾸거나 재부팅하지 않습니다. GPU 메모리는 **16GB 유지**가 기준입니다.

## 전제 조건

- `<드라이브>:\LLM`에 llama-server 런타임과 모델(GGUF). 포트는 `8080`, 키는 `ns-local`입니다.
- Windows PowerShell 5.1.
- `vgm-check`에는 HP BIOS WMI 제공자가 필요합니다. 조회하지 못하면 성공으로 처리하지 않습니다.

## 모델 선택과 측정 범위

한국어 구조화 추출에서 정확도가 우선이면 **Qwen3.5-9B-Q8_0**, 속도가 우선이면 **Qwen3.5-4B-Q8_0**입니다.

<!-- md-viz:start:models -->
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/models-dark.svg">
  <img src="docs/images/models.svg" width="640" alt="9B는 36건 중 5건을 더 맞히고, 4B는 1.8배 빨리 답한다. 문서 전체를 맞힌 비율, 4B Q8_0: 27/36 (75.0%); 문서 전체를 맞힌 비율, 9B Q8_0: 32/36 (88.9%); 요청 지연 중앙값, 4B Q8_0: 1.5767초; 요청 지연 중앙값, 9B Q8_0: 2.8379초">
</picture>
<!-- md-viz:end:models -->

> [!WARNING]
> 두 모델 모두 누락과 원문에 없는 값이 남아 있습니다. 업무에 반영하기 전에 원문과 대조하고 사용자가 확인하세요.

`llm-up`은 서버가 이미 정상 가동 중이면 그 모델을 그대로 씁니다. 새로 켤 때는 위에서부터 처음 찾은 모델을 고릅니다.

1. `models\default.txt`에 적힌 GGUF 파일(기존 4B 지정도 유지)
2. `Qwen3.5-9B-Q8_0.gguf`
3. `Qwen3.5-4B-Q8_0.gguf`
4. 가장 작은 GGUF(보조 파일 `mmproj*.gguf` 제외). 이것도 없으면 중단합니다.

<details>
<summary>측정 조건과 한계: 합성 자료 36건, 1슬롯에서 잰 값</summary>

- 합성 한국어 추출 36건을 모델별로 2회 측정했고, 문서 전체 정답 수는 두 회차가 같았습니다. 실제 Excel·메일이나 사람이 정답을 매긴 업무 자료의 결과가 아닙니다.
- 6건의 합성 요약에서는 두 모델의 우열이 섞였습니다.
- 35B 모델의 16GB 적재·성능은 미측정입니다.
- 기동·인증·산술 검증 PASS가 업무 정확도나 동시 장문 처리 성능을 뜻하지 않습니다.

| 설정 | 측정 | 일반 기동 |
|---|---|---|
| 슬롯 × 컨텍스트 | 1 × 8192 | 4 × 8192 (총 32768) |
| temperature | 요청별 0 | 서버 기본 **0.8** |
| 요청 설정 | thinking=false, JSON 스키마 | 요청하는 쪽에서 지정 |

</details>

모델 지정 PowerShell, 선택 다운로드 출처·해시, 요청 설정은 [16GB 모델 운영 정책](https://github.com/Technoetic/zbook-llm-plugin/blob/010d5e8618e59341fc82c63f836504f152c53da8/plugins/zbook-llm/docs/model-policy-16gb.md)에 있습니다.

## 문제가 생기면

`llm-check`의 종료코드:

| 코드 | 뜻 | 할 일 |
|--:|---|---|
| `0` | PASS | 없음 |
| `1` | 서버 준비 안 됨 | `llm-up`을 실행합니다. 로딩 중이면 기다린 뒤 다시 확인합니다. |
| `2` | API·인증 불일치 | 서버의 API 키 설정이 `ns-local`인지 확인합니다. |
| `3` | 추론 실패(오답·빈 응답·잘림 포함) | 출력의 오류와 서버 로그를 확인합니다. |

`vgm-check`의 종료코드:

| 코드 | 뜻 | 할 일 |
|--:|---|---|
| `0` | BIOS 설정이 16GB | 그대로 둡니다. |
| `1` | 16GB와 다름 | 출력에 나온 현재 설정값을 확인합니다. |
| `2` | BIOS 또는 RAM 조회 실패 | 조회 오류를 확인합니다. RAM 수치로 BIOS 값을 추정하지 마세요. |

- `llm-up`이 `[중단] 설치 폴더(<드라이브>:\LLM)를 찾지 못했다`를 출력하면 설치 패키지의 「2. 설치.bat」부터 실행하세요.
- 서버 로그는 `<드라이브>:\LLM\logs\server.log`입니다. 로그가 만들어지기 전에 서버가 종료되면 종료코드만 표시될 수 있습니다. 이전 버전의 `server-error.txt`는 갱신되지 않으므로 현재 오류의 근거로 쓰지 마세요.
- 서버는 `127.0.0.1`에만 바인딩합니다. `ns-local`은 공개된 로컬 설정값이라, 검증에 성공해도 실행 파일의 신원까지 보증하지는 않습니다.
- 해결이 안 되면 화면 출력을 그대로 복사해 배포자에게 보내 주세요.

## 설치 (Codex)

설치 명령은 [처음 시작하기](#처음-시작하기)에 있습니다. Codex CLI **0.150.1**로 검증했습니다. `codex.cmd`는 PowerShell 실행 정책이 `codex.ps1` 래퍼를 차단하는 경우에도 같은 CLI를 실행합니다. 기존 대화에는 새 스킬 목록이 자동 반영되지 않을 수 있습니다.

설치 확인:

```powershell
codex.cmd plugin list --json
```

업데이트:

```powershell
codex.cmd plugin marketplace upgrade zbook-tools
codex.cmd plugin add zbook-llm@zbook-tools
```

로컬 개발본은 `codex.cmd plugin marketplace add <저장소 폴더>`로 등록합니다. 원격 배포본과 같은 `zbook-tools` 이름을 쓰므로 `codex.cmd plugin marketplace list --json`으로 현재 등록 원본을 확인하세요.

## 설치 (Claude Code)

설치 명령은 [처음 시작하기](#처음-시작하기)에 있습니다. 로컬 수정본은 원격 배포 전까지 폴더로 설치합니다: `/plugin marketplace add <이 폴더 경로>`. 폴더를 지우면 플러그인도 깨지므로 지워지지 않을 위치에 두세요.

`vgm-32gb`는 0.5.0에서 제거됐습니다(GPU 16GB 유지 정책). GPU 설정 조회는 `vgm-check`를 쓰세요.

## 공통 실행부와 직접 실행

플러그인 없이 쓸 때는 저장소 루트에서 실행합니다.

```powershell
# 서버 기동이 필요할 때
powershell.exe -NoProfile -NonInteractive -ExecutionPolicy Bypass -File .\plugins\zbook-llm\scripts\llm-up.ps1
# 확인
powershell.exe -NoProfile -NonInteractive -ExecutionPolicy Bypass -File .\plugins\zbook-llm\scripts\llm-check.ps1
powershell.exe -NoProfile -NonInteractive -ExecutionPolicy Bypass -File .\plugins\zbook-llm\scripts\vgm-check.ps1
```

`llm-check.ps1`과 `llm-up.ps1`은 `-Port 18080`처럼 포트를 지정할 수 있습니다. 기동 후 같은 포트로 `llm-check.ps1`까지 통과해야 추론을 쓸 수 있는 상태입니다.

<details>
<summary>저장소 구조와 설계 이유: 두 클라이언트가 스킬과 스크립트를 공유</summary>

| 위치 | 내용 |
|---|---|
| `plugins/zbook-llm/skills/` | 스킬 지침 |
| `plugins/zbook-llm/scripts/` | PowerShell 실행부 |
| `.claude-plugin/` | Claude Code 등록 정보 |
| `.agents/plugins/marketplace.json`, 플러그인 내부 `.codex-plugin/plugin.json` | Codex 등록 정보 |

- **0.4.0**부터 두 클라이언트가 같은 스킬과 실행부를 씁니다. 스킬은 설치된 자신의 경로에서 스크립트를 찾으므로 작업 폴더나 Claude 전용 경로 변수에 의존하지 않습니다.
- 0.3.x까지의 `commands/` 지침은 같은 이름의 표준 `skills/`로 옮겼습니다. Codex에서 `source-command-*`로 중복 변환되는 문제를 막습니다. [Claude Code 스킬 문서](https://code.claude.com/docs/en/skills), [OpenAI 플러그인 변환 안내](https://developers.openai.com/plugins/guides/submit-claude-plugin).
- 서버는 출력 리디렉션 없이 숨김 창으로 백그라운드 기동합니다. 출력을 수집하는 호출자가 서버 종료까지 기다리는 문제를 피하고, 진단 기록은 서버의 `--log-file`로 남깁니다.

</details>

## 개발 검증

Windows와 Python 3에서 저장소 루트에서 실행합니다. 별도 Python 패키지는 필요하지 않습니다.

```powershell
python -m unittest discover -s tests -v
```

테스트는 실제 LLM을 켜거나 끄지 않고 BIOS도 바꾸지 않습니다. 실제 모델 로딩·Vulkan 동작과 새 대화의 사용 경험은 설치된 장비에서 따로 확인해야 합니다.

<details>
<summary>테스트가 검사하는 것</summary>

- HTTP·프로세스·BIOS 조회는 모의하고, 인자 전달은 무해한 보조 실행 파일로 확인합니다.
- 무해한 백그라운드 자식 프로세스가 계속 실행되는 동안 출력 수집을 마친 호출자가 반환하는지 검사합니다. 임시 폴더 정리는 프로세스의 실제 종료를 기다립니다.
- Codex CLI가 있으면 별도 `CODEX_HOME`과 공백·한글이 포함된 임시 설치 경로에서 실제 플러그인 설치와 `skills/list`를 검사합니다. CLI가 없으면 이 연동 검사만 건너뜁니다.
- 사용자 설치 설정이나 API 자격증명을 사용하지 않으며 모델 API 요청도 보내지 않습니다.

</details>
