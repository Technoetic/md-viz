# md-viz

**한국어** · [English](README.en.md)

md-viz는 GitHub README를 이해하기 쉽게 고치는 스킬입니다. Claude Code, Codex, Antigravity에서 씁니다. 에이전트가 저장소를 읽고, 실제 내용과 숫자로 그림을 한 장에서 세 장 그리고, 그림에 맞춰 페이지를 정리한 뒤 결과를 검사합니다.

<picture>
  <source media="(prefers-color-scheme: dark) and (max-width: 600px)" srcset="docs/art/readme/before-after-ko-phone-dark.png">
  <source media="(prefers-color-scheme: dark)" srcset="docs/art/readme/before-after-ko-dark.png">
  <source media="(max-width: 600px)" srcset="docs/art/readme/before-after-ko-phone.png">
  <img src="docs/art/readme/before-after-ko.png" width="890" alt="zbook-llm README의 첫 화면을 요청 한 번 전과 뒤로 나란히 놓은 그림. 바꾸기 전에는 글과 표뿐이다. 바꾼 뒤에는 짧은 소개와 먼저 필요한 것에 이어, 세 명령이 하는 일을 보여 주는 그림과 처음 시작하는 순서가 나온다">
</picture>

[zbook-llm](https://github.com/Technoetic/zbook-llm-plugin)의 README가 GitHub에 보이는 모습 그대로입니다. [바꾸기 전](https://github.com/Technoetic/zbook-llm-plugin/blob/010d5e8618e59341fc82c63f836504f152c53da8/README.md)과 [바꾼 뒤](docs/evaluation/pages/zbook-9/README.md)를 직접 열어 비교해 보세요. [시험에 쓴 페이지 전부, 잘된 것과 못된 것](docs/evaluation.md#open-the-pages-and-judge) · [그림 유형 전부](docs/gallery.md) (영어)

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
agy plugin install https://github.com/Technoetic/md-viz/tree/v0.7.0/plugins/md-viz
```

설치됐는지는 `claude plugin list`, `codex plugin list`, `agy plugin list`로 봅니다. 그다음 저장소에서 새 세션을 열고 이렇게 요청하세요.

```text
이 README를 GitHub에서 한눈에 들어오게 시각화해 줘.
```

**에이전트는 글도 고쳐 씁니다.** 시험에서는 원래 문장의 65%가 바뀌거나 빠졌습니다. 에이전트는 작업 폴더의 파일만 고치고 커밋하지 않습니다. 커밋하기 전에 바뀐 내용을 확인하고, 아쉬운 부분은 되돌려 달라고 하세요.

요청에 "본문은 그대로 둬."를 덧붙이면 문장이 거의 그대로 남습니다. 하지만 이렇게 만든 페이지의 점수는 md-viz 없이 만든 페이지보다 높지 않아서(3.92 대 4.05) 권하지 않습니다.

Claude Code와 Codex는 `main` 브랜치에 있는 것을 설치합니다. 이 버전에 머물려면 첫 명령에 `Technoetic/md-viz@v0.7.0`이라고 쓰세요.

<details>
<summary>이름으로 부르기, 업데이트, 지우기</summary>

스킬 이름을 직접 부르려면 Claude Code에서는 <kbd>/md-viz:md-viz</kbd>, Codex에서는 <kbd>$md-viz:md-viz</kbd>, Antigravity에서는 <kbd>/md-viz</kbd>를 입력합니다.

**Claude Code**에서 업데이트하고 다시 시작합니다.

```sh
claude plugin marketplace update technoetic-md-viz
claude plugin update md-viz@technoetic-md-viz
```

**Codex**에서 업데이트합니다.

```sh
codex plugin marketplace upgrade technoetic-md-viz
```

**Antigravity**에서는 주소의 버전을 새 버전으로 바꿔 설치 명령을 다시 실행합니다. 머물던 버전을 떠나려면 `claude plugin marketplace remove technoetic-md-viz`나 `codex plugin marketplace remove technoetic-md-viz`를 실행하고 다시 설치합니다.

지울 때: `claude plugin uninstall md-viz@technoetic-md-viz`, `codex plugin remove md-viz@technoetic-md-viz`, `agy plugin uninstall md-viz`

</details>

## 무엇이 달라지나

<!-- md-viz:start:workflow -->
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/art/readme/workflow-ko-dark.svg">
  <img src="docs/art/readme/workflow-ko.svg" width="640" alt="저장소 사실 확인부터 README 검사까지 한 번에. 1. 저장소 사실 확인: README, 코드, 테스트, 측정 결과, 실제 예 1개, 출처 파일·줄 기록; 2. 밝은·어두운 SVG 그리기: 차트 12가지 유형과 직접 그린 SVG, SVG 1~3쌍, 폭 640 px, 18 px 이상; 3. 첫 두 화면 중심으로 정리: 소개, 핵심 그림, 4단계, 긴 글 접기, 20초 이해, 심사 4.51 대 4.05; readme_check.py --since HEAD: 링크, 휴대폰 글자, 다크 쌍, 빠진 사실, 오류 시 종료 1, 제목 3,328개 차이 0">
</picture>
<!-- md-viz:end:workflow -->

- **핵심을 보여 주는 그림 한 장.** 작은 실제 예 하나로 프로젝트가 하는 일을 보여 줍니다. 에이전트가 그 프로젝트에 맞춰 직접 그립니다.
- **필요한 곳에만 넣는 차트와 도식.** 비교, 추세, 단계, 구성을 위한 [12가지 유형](docs/gallery.md)이 있습니다. 시퀀스 다이어그램, 상태도, 지도는 GitHub에 이미 있는 기능을 씁니다.
- **밝은 화면, 어두운 화면, 휴대폰.** 그림마다 GitHub 색에 맞춘 SVG가 두 장씩 나옵니다. 휴대폰에서 너무 작아지는 글자와 배경에 묻히는 글자는 경고로 알려 줍니다.
- **읽는 순서대로 놓인 페이지.** 무엇을 하는 프로젝트인지, 핵심이 무엇인지, 처음에 무엇을 하는지가 먼저 나오고 자세한 내용이 뒤따릅니다.
- **사라진 내용의 목록.** 스크립트가 새 페이지를 마지막 커밋과 비교해, 바뀌었거나 없어진 제목, 링크, 숫자, 명령, 문장을 알려 줍니다.
- **고칠 수 있는 그림.** 차트는 저장소 안의 작은 JSON 파일로, 직접 그린 그림은 평범한 SVG로 남습니다. 숫자를 고치고 명령을 한 번 실행하면 밝은 그림, 어두운 그림, 화면 낭독기용 설명이 함께 바뀝니다.

## 효과가 있나

저장소 여덟 곳의 README를 위의 요청과 함께 에이전트에게 맡겼습니다. 일부는 md-viz를 썼고 일부는 쓰지 않았습니다. 어떻게 만든 페이지인지 모르는 AI 심사자 32명이 결과 40쪽을 1점에서 5점까지 매겼습니다. 에이전트와 심사자는 모두 Claude 모델입니다. md-viz를 쓴 페이지는 0.6.0으로 만들었고, 0.7.0의 지침은 그때와 같습니다.

<!-- md-viz:start:trial -->
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/art/readme/trial-ko-dark.svg">
  <img src="docs/art/readme/trial-ko.svg" width="640" alt="md-viz를 쓰면 점수는 높아지지만 글도 많이 바뀝니다. 어느 쪽인지 모르고 매긴 AI 심사 점수: 1~5점, 길수록 좋습니다. 바뀌거나 빠진 저자의 문장: 짧을수록 좋습니다. 어느 쪽인지 모르고 매긴 AI 심사 점수, md-viz: 4.51; 어느 쪽인지 모르고 매긴 AI 심사 점수, md-viz, “본문은 그대로 둬”: 3.92; 어느 쪽인지 모르고 매긴 AI 심사 점수, md-viz 없이: 4.05; 바뀌거나 빠진 저자의 문장, md-viz: 65%; 바뀌거나 빠진 저자의 문장, md-viz, “본문은 그대로 둬”: 0.4%; 바뀌거나 빠진 저자의 문장, md-viz 없이: 11%">
</picture>
<!-- md-viz:end:trial -->

두 페이지를 직접 견준 64번 가운데 60번은 md-viz를 쓴 쪽이 앞섰습니다. 점수 차이는 0.46이고, 95% 신뢰 구간은 0.34에서 0.59까지입니다.

불리한 결과도 있습니다. 사실이 그대로이고 정확한지 묻는 항목에서 md-viz를 쓴 페이지는 4.36점, 쓰지 않은 페이지는 4.62점을 받았습니다. 심사자가 md-viz를 쓴 페이지 하나에 적은 오류는 평균 2.3개로, 쓰지 않은 페이지의 1.1개보다 많았습니다. 그 절반 이상은 에이전트가 줄이거나 뺀 예제와 설명입니다. 작업 시간도 10.8분으로, 쓰지 않은 쪽의 6.0분보다 길었습니다. 사람이 매긴 점수는 없고, 0.5.0은 같은 비교에서 졌습니다. [모든 페이지와 점수, 심사자가 지적한 점](docs/evaluation.md) (영어)

## 아무 README나 검사하기

검사는 에이전트 없이도, md-viz로 만들지 않은 페이지에도 쓸 수 있습니다. 검사할 프로젝트의 폴더에서 실행합니다(Windows에서는 명령 이름이 `python`입니다).

```sh
git clone --depth 1 --branch v0.7.0 https://github.com/Technoetic/md-viz ../md-viz
python3 ../md-viz/plugins/md-viz/skills/md-viz/scripts/readme_check.py README.md --since HEAD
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
  reworded or gone in all: 1 of 2 sentences (50 %)
README.md: 1 errors, 2 warnings; checked 1 links, 1 pictures, 0 web addresses (not opened)
```

위에서부터 대소문자가 다른 링크, 휴대폰에서 글자가 너무 작은 그림, 어두운 화면용이 없는 그림, 옛 판에는 있었는데 사라진 제목·숫자·명령·문장입니다. 오류가 있으면 종료 코드가 1입니다. GitHub Actions에서는 아래처럼 쓰고, 결과는 풀 리퀘스트의 해당 줄에 표시됩니다.

```yaml
- uses: actions/checkout@v7
- uses: Technoetic/md-viz@v0.7.0
  with:
    files: |
      README.md
      docs/*.md
```

`strict: true`를 넣으면 경고에도 실패로 끝납니다. 웹 주소는 열어 보지 않습니다. 그 일은 [lychee](https://github.com/lycheeverse/lychee)가 합니다. 제목으로 가는 링크를 판정하는 규칙은 GitHub의 실제 페이지와 견줘 보았습니다. [README 70개의 제목 3,328개에서 차이가 없었습니다](docs/evaluation.md#headings-and-links-compared-with-github) (영어).

<!-- md-viz:start:architecture -->
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/art/readme/architecture-ko-dark.svg">
  <img src="docs/art/readme/architecture-ko.svg" width="640" alt="세 에이전트가 Python 3.9+ 표준 스킬을 함께 씁니다. Claude Code, Codex, Antigravity → md-viz 스킬 · Python 3.9+ 표준 라이브러리만 사용: 차트·배지, 애니·파일 트리, 페이지 검사 → 밝은·어두운 SVG, GIF+PNG·트리, GitHub Action">
</picture>
<!-- md-viz:end:architecture -->

<details>
<summary>에이전트 없이 그리기</summary>

`../md-viz` 폴더에서 아래 명령을 실행하면 영어 README의 차트를 다시 그려 `preview/trial.svg`와 `preview/trial-dark.svg`에 저장하고, 페이지에 넣을 Markdown을 출력합니다.

```sh
python3 plugins/md-viz/skills/md-viz/scripts/svg_chart.py --type bar --spec docs/art/readme/trial.json --out preview/trial.svg
```

[모든 유형의 항목과 예제](plugins/md-viz/skills/md-viz/references/pictures.md) · [GitHub의 Mermaid, 수식, 지도, 접는 글](plugins/md-viz/skills/md-viz/references/markdown-patterns.md) (영어)

</details>

## 다른 도구가 나은 경우

| 필요한 것 | 알맞은 도구 |
|---|---|
| 시퀀스 다이어그램, 상태도, 서로 엇갈리는 화살표 | README 안의 [Mermaid](https://docs.github.com/en/get-started/writing-on-github/working-with-advanced-formatting/creating-diagrams). md-viz도 이럴 때는 Mermaid를 씁니다 |
| 지금의 빌드 상태나 버전 | [shields.io](https://shields.io)나 CI가 주는 배지 |
| 실행 중인 프로그램의 모습 | 화면 캡처나 터미널 녹화 |
| README가 아직 없는 프로젝트의 첫 README | [readme-ai](https://github.com/eli64s/readme-ai) 같은 생성기나 [readme.so](https://readme.so) 같은 편집기 |
| 프로젝트만의 분위기로 꾸민 대표 그림과 절 제목 그림 | 다른 에이전트 스킬인 [beautify-github-readme](https://github.com/oil-oil/beautify-github-readme) |

## 한계

- 에이전트는 저장소를 잘못 읽을 수 있습니다. 보고에 숫자의 출처가 나오니 확인하세요.
- 그림은 고정된 파일입니다. 확대, 말풍선, 실시간 값은 없습니다.
- 글자 폭은 흔한 시스템 글꼴을 기준으로 계산합니다. 실제 모습은 GitHub에서만 볼 수 있으니 올린 뒤 확인하세요.
- 페이지는 GitHub에 맞춰 만듭니다. PyPI는 [상대 주소로 넣은 그림을 불러오지 않습니다](https://packaging.python.org/en/latest/guides/making-a-pypi-friendly-readme/).

## 버전, 안전, 도움말

- [0.7.0 받기](https://github.com/Technoetic/md-viz/releases/tag/v0.7.0)와 [바뀐 점](CHANGELOG.md)이 있습니다. [파일의 출처를 확인](SECURITY.md#check-a-release)하거나 [같은 파일을 직접 만들어](CONTRIBUTING.md#release) 볼 수 있습니다.
- 스크립트는 지정한 파일에만 쓰고, 네트워크에 연결하지 않으며, `git` 말고는 다른 프로그램을 실행하지 않습니다. 시험은 Ubuntu에서는 Python 3.9~3.14로, Windows와 macOS에서는 그중 가장 옛 판과 새 판으로 돌립니다. [보안 문제 알리기](SECURITY.md)
- [질문하거나 오류 알리기](https://github.com/Technoetic/md-viz/issues/new/choose). 잘못 나온 그림을 보내 주시면 가장 큰 도움이 됩니다. [코드에 기여하기](CONTRIBUTING.md)

[MIT 라이선스](LICENSE)
