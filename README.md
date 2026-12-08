# azure-arch — Azure 아키텍처 도표 생성기

YAML 스펙으로 Azure 아키텍처 도표를 그리는 Agent Skill입니다.
아이콘 밑에 서비스 이름이 있고, 선 옆에 무엇이 오가는지 씁니다. 결과는 PNG 파일 하나이고, draw.io에서 바로 열어 고칠 수 있습니다.
Claude Code와 GitHub Copilot CLI에서 씁니다. AI는 스펙만 쓰고, 배치·선 경로·검사는 엔진이 항상 같은 결과로 처리합니다.

**현재 릴리스: v0.2.2**

[English](README_en.md) · [스펙 참조](skills/azure-arch/references/spec.md) ·
[아이콘](skills/azure-arch/references/icons.md)

## 주요 기능

- 공식 아이콘, 아이콘 밑 서비스 이름, 둘째 줄 역할, 얇은 직각 화살표
- 화살표 옆 흐름 글자: `label`은 가는 내용(요청), `back`은 돌아오는 내용(응답). 선·상자·틀·다른 글자와 겹치지 않게 놓음
- 중첩 경계: 리전 › VNet › 서브넷, 가용성 영역(점선), 온프레미스, 단계 박스. 왼쪽 위에 배지 아이콘
- 편집 가능한 결과: `x.drawio.png` 파일 하나. 어디에나 붙여 넣는 이미지이고, 안에 draw.io 도표가 들어 있어 draw.io에서 바로 열림. `--svg`를 주면 편집 가능한 벡터 `x.drawio.svg`도 만듦
- draw.io 셀 id = YAML id. 손으로 고친 파일과 다시 그린 파일을 id로 비교할 수 있음
- 배치 3가지: `grid`(칸 위치, 기본), `auto`(ELK 자동 배치), `manual`(px 좌표)
- 자동 검사: 겹친 상자, 상자를 지나는 선, 틀 위의 글자, 교차, 아이콘 밑 이름 누락
- Azure 공식 아이콘 700개 이상, Fluent 아이콘(사람, 장치, 건물 등)
- 라이트(기본)·다크 테마

## 예제

<table>
<tr>
<td><img src="imgs/foundry-mlops.png" alt="Microsoft Foundry MLOps" width="450"/></td>
<td><img src="imgs/foundry-mlops-dark.png" alt="Microsoft Foundry MLOps, 다크" width="450"/></td>
</tr>
<tr>
<td align="center"><em>Microsoft Foundry MLOps: 데이터 준비 → 학습 → 배포 → 모니터링 → 재학습</em></td>
<td align="center"><em>같은 도표, 다크 (<code>theme: dark</code>)</em></td>
</tr>
<tr>
<td><img src="imgs/web-3tier.png" alt="영역 중복 3계층 웹 아키텍처" width="450"/></td>
<td><img src="imgs/hub-spoke.png" alt="허브-스포크 네트워크" width="450"/></td>
</tr>
<tr>
<td align="center"><em>영역 중복 3계층 웹</em></td>
<td align="center"><em>허브-스포크 네트워크와 온프레미스 연결</em></td>
</tr>
<tr>
<td><img src="imgs/aks-microservices.png" alt="AKS 마이크로서비스" width="450"/></td>
<td><img src="imgs/data-pipeline.png" alt="데이터 파이프라인" width="450"/></td>
</tr>
<tr>
<td align="center"><em>AKS 마이크로서비스</em></td>
<td align="center"><em>데이터 파이프라인: 단계 박스와 화살표 옆 흐름</em></td>
</tr>
</table>

도표 규칙 (검사가 확인):

- Azure·Microsoft 아이콘만 씁니다(`azure:`, `fluent:`).
- 아이콘 밑에는 서비스 이름을 씁니다. 비우면 공식 이름을 자동으로 넣습니다. 역할은 `sub`에 씁니다.
- 선마다 무엇이 흐르는지 씁니다. 가는 내용은 `label`, 돌아오는 내용은 `back`입니다.
- 처리 단계는 점선 단계 박스(`style: step`)와 번호(`step: "②"`, `"(i)"`)로 씁니다.

## 빠른 시작

### 요구사항

- Python 3.10 이상
- Node.js (`layout: auto`의 자동 배치에만 필요)
- draw.io (편집할 때만 필요): 데스크톱 앱, [app.diagrams.net](https://app.diagrams.net), 또는 VS Code의 Draw.io Integration 확장

### 설치

GitHub Copilot CLI:

```bash
copilot plugin marketplace add cheolmin/azure-arch
copilot plugin install azure-arch@azure-arch
```

Claude Code:

```bash
claude plugin marketplace add cheolmin/azure-arch
claude plugin install azure-arch@azure-arch
```

다른 에이전트 (skills CLI):

```bash
npx skills add cheolmin/azure-arch -g
```

GitHub CLI:

```bash
gh skill install cheolmin/azure-arch azure-arch --scope user --agent github-copilot
gh skill install cheolmin/azure-arch azure-arch --scope user --agent claude-code
```

직접 설치: `skills/azure-arch` 폴더를 `~/.claude/skills/` 또는 `~/.copilot/skills/`에 복사합니다.

### 첫 도표 만들기

AI 어시스턴트(Copilot CLI, Claude Code 등)에 그리고 싶은 구성을 평소 말투로 설명합니다:

```text
Microsoft Foundry로 MLOps 아키텍처 그려줘. 데이터 준비부터 학습, 배포, 모니터링, 재학습까지 보이게.
```

예제 이미지는 [`skills/azure-arch/examples/*.yaml`](skills/azure-arch/examples)로 그린 것입니다. 같은 프롬프트로 비슷한 그림이 나오지만, 배치와 문구는 AI에 따라 달라집니다.

스킬은 아래 순서로 진행합니다:

1. 빠진 정보(저장 위치, 테마 등)만 묻습니다. 이미 말한 내용은 다시 묻지 않습니다.
2. 구성 요소와 흐름을 정해 YAML 스펙을 씁니다. 선마다 무엇이 오가는지 적습니다.
3. 그린 PNG를 직접 보고, 겹침이나 잘림이 있으면 스펙을 고쳐 다시 그립니다.
4. 자동 검사를 통과하면 결과 PNG 파일 하나와 스펙 경로를 알려 줍니다.

더 자세히 말할수록 원하는 그림에 가까워집니다. 예를 들면 이렇게 씁니다:

```text
Azure 3계층 웹 아키텍처 그려줘. Front Door랑 WAF로 받고, 웹·앱 VMSS는 가용성 영역 2개에 나눠 줘.
DB는 SQL Database, 세션은 Redis야.
```

스킬이 쓰는 스펙의 모양은 [`examples`](skills/azure-arch/examples) 폴더와 [스펙 참조](skills/azure-arch/references/spec.md)에 있습니다.

## 수정하기

고치는 방법은 2가지입니다. 바꾸는 범위에 따라 고릅니다.

| 바꿀 내용 | 방법 |
|---|---|
| 작은 수정: 상자 위치 조정, 색, 메모 추가, 글자 수정 | `x.drawio.png`를 draw.io(데스크톱 앱, app.diagrams.net, VS Code Draw.io Integration)에서 열어 직접 고칩니다. `.drawio.png` 끝을 그대로 두세요. VS Code는 이 이름만 편집 도표로 엽니다 |
| 구조 변경: 서비스·경계·선 추가와 삭제, 배치 변경 | YAML을 고치고 다시 그립니다. AI에 "Redis를 빼고 Cosmos DB를 추가해 줘"처럼 요청합니다 |

- draw.io에서 고친 내용은 YAML에 반영되지 않습니다. 다시 그리면 결과 파일을 덮어씁니다.
  손으로 고친 파일을 지키려면 다른 이름으로 저장한 뒤 다시 그립니다.
- draw.io의 셀 id는 YAML id와 같습니다. 두 파일을 id로 맞춰 보며 손으로 고친 내용을 YAML에 옮길 수 있습니다.

## CLI 사용법

CLI는 스킬 폴더 안의 `scripts/arch.py`입니다. 아래 예는 저장소 루트에서 실행합니다.
설치한 스킬에서는 `~/.claude/skills/azure-arch/scripts/arch.py` 또는 `~/.copilot/skills/azure-arch/scripts/arch.py`를 씁니다.

```bash
# 그리기: out/web-3tier.drawio.png (--svg를 주면 out/web-3tier.drawio.svg도)
python skills/azure-arch/scripts/arch.py render skills/azure-arch/examples/web-3tier.yaml -o out/web-3tier

# 검사: 겹침, 상자를 지나는 선, 틀 위의 글자, 교차, 아이콘 밑 이름
python skills/azure-arch/scripts/arch.py check skills/azure-arch/examples/web-3tier.yaml

# 아이콘 검색 (azure: / fluent: 접두어로 범위 지정)
python skills/azure-arch/scripts/arch.py icons "front door"
python skills/azure-arch/scripts/arch.py icons fluent:person

# 런타임 설치와 수리
python skills/azure-arch/scripts/arch.py setup
```

## YAML 스펙

전체 필드와 기본값은 [스펙 참조](skills/azure-arch/references/spec.md)를 참고하세요.

| 항목 | 주요 필드 | 설명 |
|---|---|---|
| Diagram | `title`, `theme`, `layout`, `direction`, `icon_size`, `label_size` | 도표 전체 설정. `theme`은 `light`(기본) 또는 `dark`, `layout`은 `grid`(기본), `auto`, `manual` |
| Node | `id`, `label`, `sub`, `icon`, `group`, `pos`, `step`, `style` | 아이콘 하나. `label`은 서비스 이름(비우면 자동), `sub`는 역할 |
| Group | `id`, `label`, `style`, `parent`, `icon`, `step` | 경계 틀. `style`은 `region`, `vnet`, `subnet`, `zone`, `onprem`, `boundary`, `edge`, `highlight`, `step` |
| Edge | `from`, `to`, `label`, `back`, `style`, `exit`, `enter` | 선. `label`은 가는 내용, `back`은 돌아오는 내용(양쪽 화살표) |

아이콘 이름은 [아이콘](skills/azure-arch/references/icons.md)을 참고하세요.

## 업데이트

```bash
copilot plugin update azure-arch@azure-arch
claude plugin update azure-arch@azure-arch
```

`npx skills`나 `gh skill`로 설치했다면 같은 설치 명령을 다시 실행합니다.
바뀐 Python 패키지는 다음 실행 때 자동으로 설치합니다.

## 라이선스

- 코드: MIT
- Azure Architecture Icons: 아키텍처 도표와 문서 용도로 사용 허용(Microsoft 약관)
- Fluent UI System Icons: MIT · elkjs: EPL-2.0
- draw.io는 이 프로젝트에 포함되지 않습니다. 결과 파일은 draw.io 형식을 따릅니다.
