# zbook-tools — ZBook 로컬 AI 플러그인 마켓플레이스

HP ZBook에 설치해 둔 **로컬 AI 서버**(llama.cpp Vulkan + Qwen GGUF)를 **Claude Code나 Codex에서 켜고 확인하는** 플러그인입니다. BIOS 변경, 재부팅, 모델 다운로드는 하지 않습니다.

> [!IMPORTANT]
> 서버와 모델은 이 저장소에 없습니다. 별도로 전달되는 **로컬 AI 설치 패키지**의 「2. 설치.bat」을 먼저 실행해야 합니다.

<!-- md-viz:start:commands -->
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/commands-dark.svg">
  <img src="docs/images/commands.svg" width="640" alt="zbook-llm의 세 명령이 ZBook에서 하는 일. llm-up은 default.txt 지정이 없으면 설치된 9B 모델로 서버를 켭니다. llm-check는 준비, 인증, 1+1 추론을 모두 통과해야 PASS입니다. vgm-check는 BIOS의 GPU 메모리 설정이 16 GB인지 읽고 RAM 크기를 함께 보여 줍니다">
</picture>
<!-- md-viz:end:commands -->

9B와 4B 모델이 모두 설치된 장비의 예입니다. RAM 크기는 2026-09-05에 확인한 ZBook Ultra G1a의 값입니다. Codex에서는 명령 앞의 `/`를 `$`로 바꿉니다.

[시작하기](#시작하기) · [명령](#zbook-llm) · [모델 선택](#모델-선택과-측정-범위) · [문제가 생기면](#문제가-생기면) · [직접 실행](#공통-실행부와-직접-실행)

## 시작하기

1. 로컬 AI 설치 패키지가 `<드라이브>:\LLM`에 설치되어 있는지 확인합니다([전제 조건](#전제-조건)).
2. 플러그인을 설치합니다.

   Claude Code의 입력창(한 줄씩):

   ```text
   /plugin marketplace add Technoetic/zbook-llm-plugin
   /plugin install zbook-llm@zbook-tools
   ```

   또는 Codex를 쓴다면 Windows PowerShell:

   ```powershell
   codex.cmd plugin marketplace add Technoetic/zbook-llm-plugin
   codex.cmd plugin add zbook-llm@zbook-tools
   codex.cmd plugin list --json
   ```

3. Claude Code는 **재시작**하고, Codex는 **새 대화**를 엽니다. 기존 Codex 대화에는 새 스킬이 보이지 않을 수 있습니다.
4. 서버를 켜고 확인합니다. Codex에서는 `$zbook-llm:llm-up`처럼 `$`로 시작합니다. `PASS`가 나오면 쓸 수 있습니다.

   ```text
   /zbook-llm:llm-up
   /zbook-llm:llm-check
   ```

## 플러그인

### zbook-llm

| 하고 싶은 일 | 쓰는 것 |
|---|---|
| [서버 켜기](#모델-선택과-측정-범위) | Claude Code `/zbook-llm:llm-up`<br>Codex `$zbook-llm:llm-up` |
| [연결·인증·추론 확인](#문제가-생기면) | Claude Code `/zbook-llm:llm-check`<br>Codex `$zbook-llm:llm-check` |
| [GPU 메모리가 16GB인지 확인](#문제가-생기면) | Claude Code `/zbook-llm:vgm-check`<br>Codex `$zbook-llm:vgm-check` |
| [다른 포트 쓰기](#공통-실행부와-직접-실행) | 요청에 함께 적기: `$zbook-llm:llm-check 포트 18080` |
| [기본 모델 바꾸기](https://github.com/Technoetic/zbook-llm-plugin/blob/010d5e8618e59341fc82c63f836504f152c53da8/plugins/zbook-llm/docs/model-policy-16gb.md#다음-기동에-사용할-모델-지정) | `models\default.txt` |
| [플러그인 업데이트](#설치-codex) | `codex.cmd plugin marketplace upgrade zbook-tools` |

- "로컬 LLM 상태를 확인해 줘"처럼 말로 요청해도 됩니다. 이 문서의 `/llm-up` 같은 짧은 이름도 위 명령을 뜻합니다.
- 상태 확인만 요청하면 서버를 자동으로 켜지 않습니다. `/llm-up`은 정상 가동 중인 서버를 그대로 두며, 준비·인증 검사가 실패해도 중복 기동하지 않습니다.

## 모델 선택과 측정 범위

GPU 메모리는 **16GB 유지**가 기준입니다. 한국어 구조화 추출에서 정확도가 우선이면 Qwen3.5-9B-Q8_0, 속도가 우선이면 Qwen3.5-4B-Q8_0를 씁니다.

<!-- md-viz:start:models -->
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/model-comparison-dark.svg">
  <img src="docs/images/model-comparison.svg" width="640" alt="9B는 더 정확하고, 4B는 더 빠릅니다. 문서 전체가 정답인 비율, 4B Q8: 27/36 (75.0%); 문서 전체가 정답인 비율, 9B Q8: 32/36 (88.9%); 요청 지연 중앙값, 4B Q8: 1.5767초; 요청 지연 중앙값, 9B Q8: 2.8379초">
</picture>
<!-- md-viz:end:models -->

> [!WARNING]
> 두 모델 모두 누락과 원문에 없는 값이 남아 있습니다. 업무에 반영하기 전에 원문과 대조하고 사용자가 확인해야 합니다.

`/llm-up`이 모델을 고르는 순서:

1. 정상 가동 중인 서버가 있으면 그 모델을 그대로 씁니다.
2. `models\default.txt`가 실제로 있는 GGUF 파일명 하나를 지정하면 그 모델을 씁니다. 기존 4B 지정도 유지합니다.
3. 지정이 없거나 유효하지 않으면 `Qwen3.5-9B-Q8_0.gguf`, 그다음 `Qwen3.5-4B-Q8_0.gguf`를 찾습니다.
4. 둘 다 없으면 가장 작은 GGUF를 씁니다. 보조 파일 `mmproj*.gguf`는 제외합니다. 쓸 모델이 없으면 중단합니다.

<details>
<summary>측정 조건과 한계: 실제 업무 자료가 아닌 합성 문서의 결과입니다</summary>

| 항목 | 측정할 때 | 일반 기동 |
|---|---|---|
| 슬롯과 컨텍스트 | 1슬롯, 8192 | 4슬롯 × 8192 (총 32768) |
| temperature | 요청별 0 | 서버 기본 0.8 |
| 요청 설정 | thinking=false, JSON 스키마 | 요청하는 쪽에서 지정 |

- 정답 수는 두 회차에서 같았습니다. 실제 Excel·메일이나 사람이 정답을 매긴 업무 자료의 결과가 아닙니다.
- 6건의 합성 요약에서는 두 모델의 우열이 섞였습니다.
- 기동·인증·산술 검증 PASS가 업무 정확도나 동시 장문 처리 성능을 뜻하지 않습니다.
- 35B 모델의 16GB 적재·성능은 미측정입니다.

</details>

모델 지정 방법, 선택 다운로드의 출처·해시, 요청 설정은 [16GB 모델 운영 정책](https://github.com/Technoetic/zbook-llm-plugin/blob/010d5e8618e59341fc82c63f836504f152c53da8/plugins/zbook-llm/docs/model-policy-16gb.md)에 있습니다.

## 문제가 생기면

| 결과 | 뜻 | 할 일 |
|---|---|---|
| `llm-check` 0 | PASS | 사용하면 됩니다 |
| `llm-check` 1 | 서버 준비 안 됨 | `/llm-up`으로 켭니다. 로딩 중이면 기다렸다가 다시 확인합니다 |
| `llm-check` 2 | API·인증 불일치 | 출력의 원인을 보고 API 키 설정을 확인합니다 |
| `llm-check` 3 | 추론 실패(오답·빈 응답·잘림 포함) | 서버 로그를 확인합니다 |
| `llm-up` 1 | 기동 중단 | 출력의 `[중단]` 원인과 `[다음]` 조치를 따릅니다 |
| `vgm-check` 0 | BIOS 설정이 16GB | 그대로 둡니다 |
| `vgm-check` 1 | 16GB가 아님 | 값만 알려 주며 자동으로 바꾸지 않습니다 |
| `vgm-check` 2 | BIOS나 RAM을 조회할 수 없음 | 조회 오류를 확인합니다. [16GB 확인 기준](https://github.com/Technoetic/zbook-llm-plugin/blob/010d5e8618e59341fc82c63f836504f152c53da8/plugins/zbook-llm/docs/vgm-16gb.md) |

- `[중단] 설치 폴더(<드라이브>:\LLM)를 찾지 못했다`가 나오면 설치 패키지의 「2. 설치.bat」을 먼저 실행하세요.
- 서버 로그는 `<드라이브>:\LLM\logs\server.log`입니다. 로그가 만들어지기 전에 서버가 종료되면 종료코드만 표시될 수 있습니다. 이전 버전의 `server-error.txt`는 갱신되지 않으므로 근거로 쓰지 마세요.
- `ns-local`은 공개된 로컬 설정값입니다. 검증 성공은 키 적용과 API 동작을 뜻하며, 실행 파일의 신원이나 답변의 정확도를 보증하지 않습니다. 서버는 `127.0.0.1`에만 바인딩합니다.
- 해결이 안 되면 화면 출력을 그대로 복사해 배포자에게 보내 주세요.

## 전제 조건

- `<드라이브>:\LLM`에 llama-server 런타임과 모델(GGUF). 포트는 `8080`, 키는 `ns-local`이 기본 규약입니다.
- Windows PowerShell 5.1.
- `vgm-check`에는 HP BIOS WMI 제공자가 필요합니다.

플러그인은 모델 파일을 자동으로 내려받거나 `models\default.txt`를 덮어쓰지 않습니다.

## 설치 (Codex)

설치 명령은 [시작하기](#시작하기)에 있습니다. Codex CLI **0.150.1**로 검증했습니다. `codex.cmd`는 PowerShell 실행 정책이 `codex.ps1` 래퍼를 차단해도 같은 CLI를 실행합니다.

업데이트:

```powershell
codex.cmd plugin marketplace upgrade zbook-tools
codex.cmd plugin add zbook-llm@zbook-tools
```

로컬 개발본은 `codex.cmd plugin marketplace add <저장소 폴더>`로 등록합니다. 원격 배포본과 이름(`zbook-tools`)이 같으므로 현재 등록 원본을 `codex.cmd plugin marketplace list --json`으로 확인하세요.

## 설치 (Claude Code)

설치 명령은 [시작하기](#시작하기)에 있습니다. 로컬 폴더로도 설치할 수 있습니다: `/plugin marketplace add <이 폴더 경로>`. 폴더를 지우면 플러그인도 깨지므로 지워지지 않을 위치에 두세요. 로컬 수정본은 원격 배포 전까지 이 방식으로 사용합니다.

`vgm-32gb`는 0.5.0에서 제거됐습니다(GPU 16GB 유지 정책). GPU 설정 조회는 `vgm-check`를 쓰세요.

## 공통 실행부와 직접 실행

플러그인 없이 저장소 루트에서 직접 실행할 수 있습니다.

```powershell
powershell.exe -NoProfile -NonInteractive -ExecutionPolicy Bypass -File .\plugins\zbook-llm\scripts\llm-check.ps1
powershell.exe -NoProfile -NonInteractive -ExecutionPolicy Bypass -File .\plugins\zbook-llm\scripts\vgm-check.ps1
# 서버 기동이 필요할 때
powershell.exe -NoProfile -NonInteractive -ExecutionPolicy Bypass -File .\plugins\zbook-llm\scripts\llm-up.ps1
```

`llm-check.ps1`과 `llm-up.ps1`은 `-Port 18080`처럼 포트를 지정할 수 있습니다. 기동 후 같은 포트로 `llm-check.ps1`까지 통과해야 추론을 쓸 수 있는 상태입니다.

**0.4.0**부터 두 클라이언트가 같은 스킬과 스크립트를 공유합니다.

| 위치 | 내용 |
|---|---|
| `plugins/zbook-llm/skills/` | 두 클라이언트가 함께 쓰는 지침 |
| `plugins/zbook-llm/scripts/` | 공통 PowerShell 실행부 |
| `.claude-plugin/` | Claude Code 설치 등록 정보 |
| `.agents/plugins/marketplace.json`<br>`plugins/zbook-llm/.codex-plugin/plugin.json` | Codex 설치 등록 정보 |

<details>
<summary>설계 이유: 스킬 구조와 백그라운드 기동 방식</summary>

- 스킬은 설치된 자신의 경로에서 공유 스크립트를 찾으므로 작업 폴더나 Claude 전용 경로 변수에 의존하지 않습니다.
- 0.3.x까지의 `commands/` 지침은 같은 이름의 표준 `skills/`로 옮겼습니다. Codex에서 `source-command-*`로 중복 변환되는 문제를 막으며, Claude Code의 명령 이름도 같습니다. [Claude Code 스킬 문서](https://code.claude.com/docs/en/skills), [OpenAI 플러그인 변환 안내](https://developers.openai.com/plugins/guides/submit-claude-plugin).
- 서버는 출력 리디렉션 없이 숨김 창으로 백그라운드 기동합니다. 호출자가 출력을 수집할 때 서버 종료까지 기다리는 문제를 피하고, 진단 기록은 서버의 `--log-file`로 남깁니다.

</details>

## 개발 검증

Windows와 Python 3에서 저장소 루트에서 실행합니다. 별도 Python 패키지는 필요하지 않습니다.

```powershell
python -m unittest discover -s tests -v
```

HTTP·프로세스·BIOS 조회는 모의하므로 실제 LLM 시작·종료나 BIOS 변경은 하지 않습니다. 실제 모델 로딩·Vulkan 동작과 새 대화의 사용 경험은 설치된 장비에서 따로 확인해야 합니다.

<details>
<summary>테스트가 확인하는 것: 인자 전달, 백그라운드 기동, Codex 설치</summary>

- 인자 전달은 무해한 보조 실행 파일로 확인합니다.
- 무해한 백그라운드 자식 프로세스가 계속 실행되는 동안 출력 수집을 마친 호출자가 반환하는지 검사합니다. 임시 폴더 정리는 프로세스의 실제 종료를 기다립니다.
- Codex CLI가 있으면 별도 `CODEX_HOME`과 공백·한글이 포함된 임시 설치 경로에서 실제 플러그인 설치와 `skills/list`를 검사합니다. 사용자 설치 설정이나 API 자격증명을 쓰지 않으며 모델 API 요청도 보내지 않습니다. CLI가 없으면 이 검사만 건너뜁니다.

</details>
