# zbook-tools — ZBook 로컬 AI 플러그인 마켓플레이스

같은 기종 ZBook에 설치해 둔 로컬 AI 서버(llama.cpp + Qwen)를 **Claude Code와 Codex에서 켜고 점검하는** 플러그인입니다.

<picture>
  <source media="(max-width: 767px) and (prefers-color-scheme: dark)" srcset="docs/images/overview-phone-dark.svg">
  <source media="(max-width: 767px)" srcset="docs/images/overview-phone.svg">
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/overview-dark.svg">
  <img alt="Claude Code와 Codex가 같은 스킬 세 개를 부른다. llm-up은 127.0.0.1:8080의 llama-server를 켜고, llm-check는 그 서버의 API·인증·실제 답을 검증하고, vgm-check는 HP BIOS의 GPU 메모리 설정이 16GB인지 읽기만 한다." src="docs/images/overview.svg">
</picture>

**바로 가기:** [설치 (Codex)](#설치-codex) · [설치 (Claude Code)](#설치-claude-code) · [4B와 9B 비교](#모델-선택과-측정-범위) · [문제가 생기면](#문제가-생기면)

> [!IMPORTANT]
> 이 플러그인은 AI 서버나 모델을 설치하지 않습니다. 별도로 전달하는 **로컬 AI 설치 패키지**로 `<드라이브>:\LLM`이 먼저 준비되어 있어야 합니다. ([전제 조건](#전제-조건))

## 플러그인

### zbook-llm

위는 Claude Code, 아래는 Codex에서 부르는 이름입니다.

| 부르는 이름 | 하는 일 |
|---|---|
| `/zbook-llm:llm-up`<br>`$zbook-llm:llm-up` | **서버를 켭니다.** 정상 가동 중인 서버와 유효한 기본 모델 지정은 그대로 두고, 준비·인증 검사에 실패하면 중복 기동하지 않습니다. |
| `/zbook-llm:llm-check`<br>`$zbook-llm:llm-check` | **서버가 실제로 답하는지 검증합니다.** 자동으로 켜거나 재시작하지 않습니다. |
| `/zbook-llm:vgm-check`<br>`$zbook-llm:vgm-check` | **GPU 메모리가 16GB인지 읽기 전용으로 확인합니다.** 설치 RAM과 Windows에서 보이는 RAM을 구분해 출력합니다. |

"로컬 LLM 상태를 확인해 줘"처럼 자연어로 요청해도 됩니다. 포트를 바꿨다면 함께 적으세요(예: `$zbook-llm:llm-check 포트 18080`). 아래에서 `/llm-up`처럼 줄여 쓴 이름도 위 스킬을 뜻합니다.

`llm-check`는 세 단계를 모두 통과해야 PASS입니다. 멈춘 단계가 곧 종료코드입니다.

```mermaid
flowchart TD
    A["준비 상태<br/>/health 응답"] -->|통과| B["API·인증<br/>무인증·틀린 키는 거부"]
    B -->|통과| C["실추론<br/>1+1의 답이 2, 정상 종료"]
    C -->|통과| P(["종료코드 0<br/>PASS"])
    A -->|실패| E1["종료코드 1<br/>서버 준비 안 됨"]
    B -->|실패| E2["종료코드 2<br/>API·인증 불일치"]
    C -->|실패| E3["종료코드 3<br/>추론 실패"]
```

## 설치 (Codex)

Windows PowerShell에서 실행합니다. Codex CLI **0.150.1**로 검증했습니다.

```powershell
codex.cmd plugin marketplace add Technoetic/zbook-llm-plugin
codex.cmd plugin add zbook-llm@zbook-tools
codex.cmd plugin list --json
```

설치 후 **새 Codex 대화**를 열고 `$zbook-llm:llm-check`를 선택하세요. 서버가 꺼져 있다면 `$zbook-llm:llm-up`으로 켭니다. 기존 대화에는 새 스킬 목록이 자동 반영되지 않을 수 있습니다.

<details>
<summary>업데이트, 로컬 개발본, <code>codex.cmd</code>를 쓰는 이유</summary>

업데이트:

```powershell
codex.cmd plugin marketplace upgrade zbook-tools
codex.cmd plugin add zbook-llm@zbook-tools
```

로컬 개발본은 `codex.cmd plugin marketplace add <저장소 폴더>`로 등록할 수 있습니다. 원격 배포본과 같은 `zbook-tools` 이름을 쓰므로 현재 등록 원본을 `codex.cmd plugin marketplace list --json`으로 확인하고 선택하세요.

`codex.cmd`는 PowerShell 실행 정책에 의해 `codex.ps1` 래퍼가 차단되는 경우에도 같은 CLI를 실행합니다.

</details>

## 설치 (Claude Code)

```
/plugin marketplace add Technoetic/zbook-llm-plugin
/plugin install zbook-llm@zbook-tools
```

설치 후 Claude Code를 재시작하고 `/zbook-llm:llm-check`를 실행하세요.

<details>
<summary>로컬 폴더로 설치, 이전 버전에서 바뀐 점</summary>

로컬 폴더로도 설치할 수 있습니다: `/plugin marketplace add <이 폴더 경로>`. 이 방식은 폴더를 지우면 플러그인도 깨지므로, 지워지지 않을 위치에 두세요. 로컬 수정본은 원격 배포 전까지 이 방식으로 사용하세요.

기존 `llm-check`, `llm-up`, `vgm-check` 기능은 표준 스킬로 제공됩니다. `vgm-32gb`는 0.5.0에서 제거됐습니다(GPU 16GB 유지 정책). GPU 설정 조회는 `vgm-check`를 쓰세요.

</details>

## 전제 조건

| 필요한 것 | 내용 |
|---|---|
| 로컬 AI 설치 패키지 | 별도 전달. `<드라이브>:\LLM`에 llama-server(llama.cpp Vulkan)와 모델(GGUF), 포트 `8080`, 키 `ns-local` |
| Windows PowerShell | 5.1 |
| HP BIOS WMI 제공자 | `vgm-check`에만 필요. 조회 불가와 16GB 불일치는 성공으로 처리하지 않음 |

- 설치 패키지가 없으면 `/llm-check`는 종료코드 1(서버 미가동), `/llm-up`은 `[중단] 설치 폴더를 찾지 못했다`로 안내합니다. 설치 패키지의 「2. 설치.bat」을 먼저 실행하세요.
- 모델은 이미 설치된 GGUF에서 고릅니다. 모델 파일을 자동 다운로드하거나 `models\default.txt`를 덮어쓰지 않습니다.
- GPU 메모리는 **16GB 유지**가 기준입니다. BIOS 변경·재부팅 기능은 제공하지 않습니다. 35B 모델의 16GB 적재·성능은 미측정입니다.

## 모델 선택과 측정 범위

한국어 구조화 추출에서 정확도가 우선이면 **Qwen3.5-9B-Q8_0**, 속도가 우선이면 **Qwen3.5-4B-Q8_0**를 권장합니다.

<picture>
  <source media="(max-width: 767px) and (prefers-color-scheme: dark)" srcset="docs/images/model-comparison-phone-dark.svg">
  <source media="(max-width: 767px)" srcset="docs/images/model-comparison-phone.svg">
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/model-comparison-dark.svg">
  <img alt="합성 한국어 추출 36건 비교. 문서 전체 정답은 9B 32/36(88.9%), 4B 27/36(75.0%). 요청 지연 중앙값은 9B 2.8379초, 4B 1.5767초." src="docs/images/model-comparison.svg">
</picture>

> [!WARNING]
> 두 모델 모두 누락과 원문에 없는 값이 남아 있습니다. 업무에 반영하기 전에 원문과 대조하고 사용자가 확인하세요.

<details>
<summary>측정 조건과 한계</summary>

- 합성 한국어 추출 36건을 모델별 2회 측정했고, 문서 전체 정답 수는 두 회차에서 같았습니다.
- 실제 Excel·메일이나 사람이 정답을 매긴 업무 자료의 결과가 아닙니다. 6건의 합성 요약에서는 우열이 섞였습니다.
- 측정 조건은 **1슬롯·8192 컨텍스트, 요청별 temperature=0·thinking=false·JSON 스키마**입니다.
- 일반 기동은 **4슬롯 × 8192 (총 32768)**이며 서버 기본 temperature **0.8**은 바꾸지 않습니다.
- 기동·인증·산술 검증 PASS가 업무 정확도나 동시 장문 처리 성능을 뜻하지 않습니다.

</details>

`/llm-up`은 위에서부터 차례로 보고 처음 맞는 것을 씁니다.

1. **이미 켜진 서버:** 정상 가동 중이면 그 모델을 그대로 사용합니다.
2. **직접 지정한 모델:** `models\default.txt`가 존재하는 GGUF 파일명만 지정하면 따릅니다. 기존 4B 지정도 유지합니다.
3. **권장 모델:** `Qwen3.5-9B-Q8_0.gguf`, 없으면 `Qwen3.5-4B-Q8_0.gguf`.
4. **그 밖의 모델:** 가장 작은 GGUF. `mmproj*.gguf` 보조 파일은 제외하며, 쓸 모델이 없으면 중단합니다.

모델 지정 PowerShell, 선택 다운로드 출처·해시, 요청 설정, 측정 조건과 한계는 [16GB 모델 운영 정책](https://github.com/Technoetic/zbook-llm-plugin/blob/010d5e8618e59341fc82c63f836504f152c53da8/plugins/zbook-llm/docs/model-policy-16gb.md)에 정리했습니다.

## 문제가 생기면

`/llm-check`가 알려 주는 종료코드부터 보세요.

| 종료코드 | 뜻 | 먼저 할 일 |
|:---:|---|---|
| `0` | PASS | 없음 |
| `1` | 서버 준비 안 됨 | `/llm-up` 실행. 로딩 중이면 기다린 뒤 재검증 |
| `2` | API·인증 불일치 | 포트와 API 키 설정 확인 |
| `3` | 추론 실패(오답·빈 응답·잘림 포함) | 서버 로그 확인 |

- 서버 로그는 `<드라이브>:\LLM\logs\server.log`입니다. 로그가 만들어지기 전에 서버가 종료되면 상세 원인 없이 종료코드만 표시될 수 있습니다.
- 해결이 안 되면 화면 출력을 그대로 복사해 배포자에게 보내 주세요.

<details>
<summary>검증이 보증하는 범위와 로그 기록 방식</summary>

`ns-local`은 공개된 로컬 설정값입니다. 검증 성공은 키 적용과 API 동작을 뜻하며 실행 파일의 신원이나 업무 답변의 정확도를 보증하지 않습니다. 서버는 `127.0.0.1`에만 바인딩합니다.

서버는 출력 리디렉션 없이 숨김 창으로 백그라운드 기동합니다. 호출자가 출력을 수집할 때 서버 종료까지 기다리는 문제를 피하고, 진단 기록은 서버의 `--log-file`로 남깁니다. 이전 버전의 `server-error.txt`는 갱신하지 않으므로 현재 기동의 오류 근거로 사용하지 마세요.

</details>

## 공통 실행부와 직접 실행

**0.4.0**부터 두 클라이언트가 같은 스킬과 PowerShell 실행부를 공유합니다.

| 위치 | 내용 |
|---|---|
| `plugins/zbook-llm/skills/` | 실제 지침(공용) |
| `plugins/zbook-llm/scripts/` | PowerShell 실행부(공용) |
| `.claude-plugin/` | Claude Code 등록 정보 |
| `.agents/plugins/marketplace.json`<br>`plugins/zbook-llm/.codex-plugin/plugin.json` | Codex 등록 정보 |

<details>
<summary>플러그인 없이 스크립트 직접 실행</summary>

저장소 루트에서 실행합니다.

```powershell
powershell.exe -NoProfile -NonInteractive -ExecutionPolicy Bypass -File .\plugins\zbook-llm\scripts\llm-check.ps1
powershell.exe -NoProfile -NonInteractive -ExecutionPolicy Bypass -File .\plugins\zbook-llm\scripts\vgm-check.ps1
# 서버 기동이 필요할 때
powershell.exe -NoProfile -NonInteractive -ExecutionPolicy Bypass -File .\plugins\zbook-llm\scripts\llm-up.ps1
```

`llm-check.ps1`과 `llm-up.ps1`은 `-Port 18080`처럼 포트를 지정할 수 있습니다. 기동 후 같은 포트로 `llm-check.ps1`까지 통과해야 추론 사용 가능으로 보고합니다.

</details>

<details>
<summary>스킬이 스크립트를 찾는 방식과 <code>commands/</code>에서 옮긴 이유</summary>

스킬은 설치된 자신의 경로에서 공유 스크립트를 찾아 실행하므로 작업 폴더나 Claude 전용 경로 변수에 의존하지 않습니다.

0.3.x까지의 `commands/` 지침은 같은 이름의 표준 `skills/`로 옮겼습니다. Codex에서 `source-command-*`로 중복 변환되는 문제를 막으며, Claude Code의 플러그인 스킬 명령도 같은 이름을 사용합니다. [Claude Code 스킬 문서](https://code.claude.com/docs/en/skills), [OpenAI 플러그인 변환 안내](https://developers.openai.com/plugins/guides/submit-claude-plugin).

</details>

## 개발 검증

Windows와 Python 3에서 저장소 루트에서 실행합니다. 별도 Python 패키지는 필요하지 않습니다.

```powershell
python -m unittest discover -s tests -v
```

실제 LLM 시작·종료나 BIOS 변경은 하지 않습니다. 이 문서의 그림은 `python docs/images/make_images.py`로 다시 만듭니다.

<details>
<summary>테스트가 확인하는 것과 확인하지 않는 것</summary>

테스트는 HTTP·프로세스·BIOS 조회를 모의하고, 인자 전달은 무해한 보조 실행 파일로 확인합니다. 무해한 백그라운드 자식 프로세스가 계속 실행되는 동안 출력 수집을 마친 호출자가 반환하는지도 검사하며, 임시 폴더 정리는 프로세스의 실제 종료를 기다립니다.

Codex CLI가 있으면 별도 `CODEX_HOME`과 공백·한글이 포함된 임시 설치 경로에서 실제 플러그인 설치와 `skills/list`를 검사합니다. 사용자 설치 설정이나 API 자격증명을 사용하지 않으며 모델 API 요청도 보내지 않습니다. CLI가 없으면 이 연동 검사만 건너뜁니다.

실제 모델 로딩·Vulkan 동작과 새 대화의 사용 경험은 설치된 장비에서 별도 확인해야 합니다.

</details>
