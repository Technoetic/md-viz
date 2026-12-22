# md-viz

[English](README.md) · **한국어**

md-viz는 GitHub README를 이해하기 쉽게 고치는 스킬입니다. Claude Code, Codex, Antigravity에서 씁니다. 에이전트가 저장소를 읽고, 실제 내용과 숫자로 그림을 한 장에서 세 장 그리고, 그림에 맞춰 글을 정리한 뒤 결과를 검사합니다.

<!-- md-viz:start:idea -->
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/art/readme/before-after-ko-dark.svg">
  <img src="docs/art/readme/before-after-ko.svg" width="640" alt="요청 한 문장으로, 글뿐이던 페이지가 핵심부터 보여 주는 페이지가 된다. 바꾸기 전: files-to-prompt의 README는 글과 명령뿐이다. 요청 한 문장 뒤에는 명령과 그림이 먼저 나온다. main.py, todo.md, util.py가 프롬프트 하나로 합쳐지고, 그 아래에 옵션 표가 이어진다">
</picture>
<!-- md-viz:end:idea -->

실제로 나온 결과이고, 12개 페이지 가운데 점수가 가장 높았던 것입니다. 요청은 같은 뜻의 영어 문장으로 했습니다. [files-to-prompt](https://github.com/simonw/files-to-prompt) 페이지의 [바꾸기 전](https://github.com/simonw/files-to-prompt/blob/1b234ff6dccb2ca3e56b5c256696558fb85306dc/README.md)과 [바꾼 뒤](docs/evaluation/pages/files-5/README.md)를 열어 비교해 보세요. [점수가 가장 낮았던 페이지](docs/evaluation/pages/xsv-7/README.md)도 볼 수 있습니다. [시험에 쓴 페이지 전부](docs/evaluation.md#open-the-pages-and-judge) · [그림 유형 전부](docs/gallery.md) (영어)

[시작하기](#시작하기) · [무엇이 달라지나](#무엇이-달라지나) · [효과가 있나](#효과가-있나) · [아무 README나 검사하기](#아무-readme나-검사하기) · [다른 도구](#다른-도구가-나은-경우) · [한계](#한계)

## 시작하기

세 에이전트 중 하나와 Python 3.9 이상이 있으면 됩니다. 그 밖에 설치되는 것은 없습니다.

**Claude Code**

```sh
claude plugin marketplace add Technoetic/md-viz
claude plugin install md-viz@technoetic-md-viz
```

**Codex**

```sh
codex plugin marketplace add Technoetic/md-viz
codex plugin add md-viz@technoetic-md-viz
```

**Antigravity**

```sh
agy plugin install https://github.com/Technoetic/md-viz/tree/v0.6.0/plugins/md-viz
```

설치한 뒤 저장소에서 새 세션을 열고 이렇게 요청하세요.

```text
이 README를 GitHub에서 한눈에 들어오게 시각화해 줘.
```

스킬 이름을 직접 부르려면 Claude Code에서는 <kbd>/md-viz:md-viz</kbd>, Codex에서는 <kbd>$md-viz:md-viz</kbd>, Antigravity에서는 <kbd>/md-viz</kbd>를 입력합니다. 에이전트는 작업 폴더의 파일만 고치고 커밋하지 않습니다. 커밋하기 전에 바뀐 내용을 확인하세요. 글을 그대로 두고 싶으면 요청에 "본문은 그대로 둬"를 덧붙이세요.

<details>
<summary>설치된 버전 보기, 업데이트, 한 버전에 머물기, 지우기</summary>

설치됐는지, 어느 버전인지 볼 때: `claude plugin list`, `codex plugin list`, `agy plugin list`

**Claude Code**에서 업데이트하고 다시 시작합니다.

```sh
claude plugin marketplace update technoetic-md-viz
claude plugin update md-viz@technoetic-md-viz
```

**Codex**에서 업데이트합니다.

```sh
codex plugin marketplace upgrade technoetic-md-viz
```

**Antigravity**에서는 주소의 버전을 새 버전으로 바꿔 설치 명령을 다시 실행합니다.

**한 버전에 머물기:** Claude Code와 Codex는 `main` 브랜치에 있는 것을 설치합니다. 첫 명령에 `Technoetic/md-viz@v0.6.0`이라고 쓰면 이 버전을 받아 계속 씁니다. 나중에 다른 버전으로 바꾸려면 `claude plugin marketplace remove technoetic-md-viz`나 `codex plugin marketplace remove technoetic-md-viz`를 실행하고 다시 설치합니다.

지울 때: `claude plugin uninstall md-viz@technoetic-md-viz`, `codex plugin remove md-viz@technoetic-md-viz`, `agy plugin uninstall md-viz`

</details>

## 무엇이 달라지나

- **핵심을 보여 주는 그림 한 장.** 작은 실제 예 하나로 프로젝트가 하는 일을 보여 줍니다. 아래 그림처럼 에이전트가 그 프로젝트에 맞춰 직접 그립니다.
- **필요한 곳에만 넣는 차트와 도식.** 비교, 추세, 단계, 구성을 위한 [12가지 유형](docs/gallery.md)이 있습니다. 시퀀스 다이어그램, 상태도, 지도는 GitHub에 이미 있는 기능을 씁니다.
- **밝은 화면, 어두운 화면, 휴대폰.** 그림마다 GitHub 색에 맞춘 SVG가 두 장씩 나옵니다. 차트의 글자는 휴대폰에서도 10px 이상이고, 직접 그린 그림에서 9px보다 작아지는 글자는 경고로 알려 줍니다.
- **읽는 순서대로 놓인 페이지.** 무엇을 하는 프로젝트인지, 핵심이 무엇인지, 처음에 무엇을 입력하는지가 먼저 나오고 자세한 내용이 뒤따릅니다. 긴 출력은 접어 둡니다.
- **사라진 내용의 목록.** 스크립트가 새 페이지를 마지막 커밋과 비교해 없어진 제목, 링크, 숫자, 명령, 옵션을 알려 주고, 바뀐 문장이 몇 개인지도 셉니다. 에이전트는 그 가운데 독자에게 필요한 것을 되살립니다.
- **고칠 수 있는 그림.** 차트는 저장소 안의 작은 JSON 파일로, 직접 그린 그림은 평범한 SVG로 남습니다. 숫자를 고치고 명령을 한 번 실행하면 밝은 그림, 어두운 그림, 화면 낭독기용 설명이 함께 바뀝니다.

아래는 노트북에서 로컬 AI 서버를 켜고 점검하는 [zbook-llm](https://github.com/Technoetic/zbook-llm-plugin)을 위해 에이전트가 그린 그림입니다([페이지 전체](docs/evaluation/pages/zbook-7/README.md)).

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/evaluation/pages/zbook-7/docs/skills-dark.svg">
  <img src="docs/evaluation/pages/zbook-7/docs/skills.svg" width="640" alt="세 명령이 ZBook에서 하는 일. llm-up은 설치된 모델 중 Qwen3.5-9B를 먼저 골라 127.0.0.1:8080에 서버를 켠다. llm-check는 서버 준비, 틀린 키 거부, 1+1의 답 2를 확인하면 PASS를 낸다. vgm-check는 BIOS의 GPU 메모리 16GB, 설치 RAM 64GiB, Windows에서 보이는 RAM 47.78GiB를 읽는다">
</picture>

<details>
<summary>에이전트가 일을 마치고 남기는 보고 (이 페이지를 고친 뒤의 원문)</summary>

> README 첫 화면을 두 문장 소개, 설치 패키지가 먼저 필요하다는 알림, 세 명령이 하는 일을 그린 그림, 4단계 시작하기 순으로 바꿨습니다.
>
> - 그림은 2개이고 밝은·어두운 테마용이 따로 있습니다. `docs/skills.svg`는 세 명령의 동작, `docs/models.svg`는 4B·9B의 정답 수와 지연입니다. 수치는 저장소의 정책 문서와 기존 README에서 가져왔습니다.
> - 종료코드는 할 일을 붙인 표로 바꾸고, 측정 조건·저장소 구조·테스트 설명은 접었습니다.
> - `llm-up` 중단 메시지를 스크립트의 실제 문구로 고쳤습니다. 제목 `zbook-llm`은 없앴습니다.
>
> 확인할 것: `docs/vgm-32gb.md`는 `/vgm-32gb`가 아직 별칭이라고 적지만 0.5.0에서 제거된 명령입니다. 이 파일은 고치지 않았습니다.
>
> 링크 검사는 오류 0건입니다. 실제 서버 기동, 설치 명령, 외부 링크 2개, GitHub 화면은 확인하지 못했습니다. 커밋하지 않았습니다.

에이전트가 적은 작업 시간은 7분입니다. [모든 페이지의 보고](docs/evaluation/reports.json) (대부분 영어)

</details>

## 효과가 있나

여러 에이전트가 같은 요청을 받고 저장소 여섯 곳의 README를 고쳤습니다. md-viz를 쓴 페이지가 12개, 쓰지 않은 페이지가 12개입니다. 어느 쪽인지 모르는 심사자 24명이 데스크톱, 휴대폰, 어두운 화면에서 GitHub에 보이는 모습 그대로 점수를 매겼습니다.

<!-- md-viz:start:trial -->
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/art/readme/trial-ko-dark.svg">
  <img src="docs/art/readme/trial-ko.svg" width="640" alt="0.5 판은 md-viz 없이 만든 페이지에 뒤졌고, 0.6 판은 앞섭니다. 어느 쪽인지 모르고 매긴 AI 심사 점수(1~5). 길수록 좋습니다. 0.5.0 판: md-viz 사용 3.56, 사용 안 함 4.43; 0.6.0 판: md-viz 사용 4.42, 사용 안 함 3.90">
</picture>
<!-- md-viz:end:trial -->

둘씩 견준 96번 가운데 90번은 0.6.0으로 만든 페이지가 쓰지 않은 페이지보다 위였습니다. 스크립트를 고친 뒤 작게 다시 한 시험에서는 24번 모두 위였습니다. 이때 심사자가 가장 많이 꼽은 약점은 원저자의 글을 부탁받은 것보다 많이 고치고 줄인다는 점입니다. "사실을 지켰고 정확한가"라는 물음에서는 4.35 대 4.58로 뒤졌습니다. 0.5.0은 그 가운데 저장소 두 곳에서 따로 한 시험에서 졌고, 0.6.0의 초안 하나도 졌습니다. 작업한 쪽도 심사한 쪽도 사람이 아니라 Claude 모델이었으므로, 증명이 아니라 참고 자료로 읽어 주세요. [페이지 52개, 전체 점수, 심사자가 지적한 점](docs/evaluation.md) (영어)

## 아무 README나 검사하기

검사는 에이전트 없이도, md-viz로 만들지 않은 페이지에도 쓸 수 있습니다. 검사할 프로젝트의 폴더에서 실행합니다(macOS와 Linux에서는 명령 이름이 `python3`일 수 있습니다).

```sh
git clone --depth 1 --branch v0.6.0 https://github.com/Technoetic/md-viz ../md-viz
python ../md-viz/plugins/md-viz/skills/md-viz/scripts/readme_check.py README.md --since HEAD
```

급하게 고친 페이지에는 이렇게 알려 줍니다.

```text
README.md:9: error: The link 'docs/setup.md' does not exist. There is 'Setup.md', and GitHub treats these as different names
README.md:5: warning: On a phone the smallest text of speed.svg is 5.6 px high. Use larger text
README.md:5: warning: speed.svg has no version for the dark theme. Use <picture> with a (prefers-color-scheme: dark) source
README.md: in the version HEAD, but not in this one (line numbers of the old page, --json also names the sentences):
  line 5: heading: Speed
  line 7: number: 1.5767
  line 12: code: brew install slowlog
  reworded or gone: 1 of 1 sentences in 'Speed'
README.md: 1 errors, 2 warnings; checked 1 links, 1 pictures, 0 web addresses (not opened)
```

위에서부터 대소문자가 다른 링크, 휴대폰에서 글자가 너무 작은 그림, 어두운 화면용이 없는 그림, 옛 판에는 있었는데 사라진 제목·숫자·명령입니다. 오류가 있으면 종료 코드가 1입니다. GitHub Actions에서는 아래처럼 쓰고, 결과는 풀 리퀘스트의 해당 줄에 표시됩니다.

```yaml
- uses: actions/checkout@v7
- uses: Technoetic/md-viz@v0.6.0
  with:
    files: |
      README.md
      docs/*.md
```

`strict: true`를 넣으면 경고에도 실패로 끝납니다. 웹 주소는 열어 보지 않습니다. 그 일은 [lychee](https://github.com/lycheeverse/lychee)가 합니다. 제목으로 가는 링크를 판정하는 규칙은 GitHub의 실제 페이지와 견줘 보았습니다. [README 70개의 제목 3,328개에서 차이가 없었습니다](docs/evaluation.md#headings-and-links-compared-with-github) (영어).

<details>
<summary>에이전트 없이 그리기</summary>

`../md-viz` 폴더에서 아래 명령을 실행하면 위의 차트를 다시 그려 `preview/trial.svg`와 `preview/trial-dark.svg`에 저장하고, 페이지에 넣을 Markdown을 출력합니다.

```sh
python plugins/md-viz/skills/md-viz/scripts/svg_chart.py --type bar --spec docs/art/readme/trial.json --out preview/trial.svg
```

[모든 유형의 항목과 예제](plugins/md-viz/skills/md-viz/references/pictures.md) · [GitHub의 Mermaid, 수식, 지도, 접는 글](plugins/md-viz/skills/md-viz/references/markdown-patterns.md) (영어)

</details>

## 다른 도구가 나은 경우

| 필요한 것 | 알맞은 도구 |
|---|---|
| 시퀀스 다이어그램, 상태도, 서로 엇갈리는 화살표 | README 안의 [Mermaid](https://docs.github.com/en/get-started/writing-on-github/working-with-advanced-formatting/creating-diagrams). md-viz도 이럴 때는 Mermaid를 씁니다 |
| 지금의 빌드 상태나 버전 | [shields.io](https://shields.io)나 CI가 주는 배지. md-viz의 배지는 바뀌지 않는 파일입니다 |
| 점이 수천 개인 통계 그림 | Matplotlib, ggplot2, Vega-Lite |
| 실행 중인 프로그램의 모습 | 화면 캡처나 터미널 녹화 |
| README가 아직 없는 프로젝트의 첫 README | [readme-ai](https://github.com/eli64s/readme-ai) 같은 생성기나 [readme.so](https://readme.so) 같은 편집기. md-viz는 이미 있는 페이지를 고칩니다 |
| 프로젝트만의 분위기로 꾸민 대표 그림과 절 제목 그림 | 다른 에이전트 스킬인 [beautify-github-readme](https://github.com/oil-oil/beautify-github-readme). md-viz는 사실을 그림으로 보여 주고 GitHub의 색을 씁니다 |

## 한계

- 그림은 고정된 파일입니다. 확대, 말풍선, 실시간 값은 없습니다.
- 글자 폭은 흔한 시스템 글꼴을 기준으로 계산합니다. 실제 모습은 GitHub에서만 볼 수 있으니 올린 뒤 확인하세요.
- 페이지는 GitHub에 맞춰 만듭니다. PyPI는 [상대 주소로 넣은 그림을 불러오지 않습니다](https://packaging.python.org/en/latest/guides/making-a-pypi-friendly-readme/).
- 에이전트는 저장소를 잘못 읽을 수 있습니다. 보고에 숫자의 출처가 나오니 확인하세요.
- 시험은 Ubuntu에서는 Python 3.9~3.14로, Windows와 macOS에서는 그중 가장 옛 판과 새 판으로 돌립니다.

## 버전, 안전, 도움말

- [0.6.0 받기](https://github.com/Technoetic/md-viz/releases/tag/v0.6.0)와 [바뀐 점](CHANGELOG.md)이 있습니다. [파일의 출처를 확인](SECURITY.md#check-a-release)하거나 [같은 파일을 직접 만들어](CONTRIBUTING.md#release) 볼 수 있습니다.
- 스크립트는 지정한 파일에만 쓰고, 네트워크에 연결하지 않으며, `git` 말고는 다른 프로그램을 실행하지 않습니다. [보안 문제 알리기](SECURITY.md)
- [질문하거나 오류 알리기](https://github.com/Technoetic/md-viz/issues/new/choose). 잘못 나온 그림을 보내 주시면 가장 큰 도움이 됩니다. [코드에 기여하기](CONTRIBUTING.md)

[MIT 라이선스](LICENSE)
