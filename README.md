# azure-arch

**말로 설명하면 Azure 아키텍처 도표를 그려 주는 Agent Skill입니다.**
GitHub Copilot CLI와 Claude Code에서 씁니다. 결과는 PNG 파일 하나이고, draw.io에서 그대로 열어 고칠 수 있습니다.

[English](README_en.md) · [스펙 참조](skills/azure-arch/references/spec.md) · [아이콘](skills/azure-arch/references/icons.md) · 현재 릴리스 **v0.2.2**

<img src="imgs/foundry-mlops.png" alt="Microsoft Foundry MLOps 아키텍처"/>

<p align="center"><em>"Microsoft Foundry로 MLOps 아키텍처 그려줘"로 그린 예 · 스펙: <a href="skills/azure-arch/examples/foundry-mlops.yaml"><code>examples/foundry-mlops.yaml</code></a></em></p>

## 특징

| | |
|---|---|
| **읽기 쉬운 아키텍처 도표** | 공식 아이콘, 아이콘 밑 서비스 이름, 둘째 줄 역할, 얇은 직각 화살표, 리전 › VNet › 서브넷 틀 |
| **선마다 무엇이 오가는지** | 가는 내용(`label`)과 돌아오는 내용(`back`)을 선 옆에 씁니다. 선·상자·다른 글자와 겹치지 않게 놓습니다 |
| **고칠 수 있는 결과** | `x.drawio.png` 하나가 이미지이면서 draw.io 도표입니다. 문서에 붙이고, draw.io에서 열어 고칩니다 |
| **항상 같은 결과** | AI는 YAML 스펙만 씁니다. 배치, 선 경로, 검사는 엔진이 합니다. 같은 스펙은 항상 같은 그림이 됩니다 |
| **공식 아이콘** | Azure 공식 아이콘 700개 이상과 Fluent 아이콘(사람, 장치, 건물 등) |
| **자동 검사** | 겹친 상자, 상자를 지나는 선, 틀 위의 글자, 이름 없는 아이콘, 너무 길거나 높은 그림(3.5:1 초과)을 찾아 AI가 다시 그리게 합니다 |

## 시작하기

**1. 설치합니다.** Python 3.10 이상이 필요합니다. 첫 실행 때 아이콘과 패키지를 자동으로 받습니다.

```bash
# GitHub Copilot CLI
copilot plugin marketplace add cheolmin/azure-arch
copilot plugin install azure-arch@azure-arch

# Claude Code
claude plugin marketplace add cheolmin/azure-arch
claude plugin install azure-arch@azure-arch
```

<details>
<summary>다른 설치 방법</summary>

```bash
# 다른 에이전트 (skills CLI)
npx skills add cheolmin/azure-arch -g

# GitHub CLI
gh skill install cheolmin/azure-arch azure-arch --scope user --agent github-copilot
gh skill install cheolmin/azure-arch azure-arch --scope user --agent claude-code
```

직접 설치: `skills/azure-arch` 폴더를 `~/.claude/skills/` 또는 `~/.copilot/skills/`에 복사합니다.

</details>

**2. 평소 말투로 요청합니다.**

```text
Microsoft Foundry로 MLOps 아키텍처 그려줘. 데이터 준비부터 학습, 배포, 모니터링, 재학습까지 보이게.
```

자세히 말할수록 원하는 그림에 가까워집니다.

```text
Azure 3계층 웹 아키텍처 그려줘. Front Door랑 WAF로 받고, 웹·앱 VMSS는 가용성 영역 2개에 나눠 줘.
DB는 SQL Database, 세션은 Redis야.
```

**3. 결과를 받습니다.** 스킬은 빠진 정보(저장 위치 등)만 묻습니다. 그다음 YAML 스펙을 쓰고, 그리고, 검사하고, 그림을 직접 보고 고칩니다.
끝나면 `x.drawio.png` 파일 하나와 스펙 경로를 알려 줍니다.

> [!NOTE]
> 배치와 문구는 AI가 쓰는 스펙에 따라 달라집니다. 같은 프롬프트로도 위 그림과 비슷하지만 똑같지는 않은 그림이 나옵니다.
> 위 그림과 똑같이 그리려면 [`foundry-mlops.yaml`](skills/azure-arch/examples/foundry-mlops.yaml) 같은 예제 YAML을 주고 "이 스펙으로 그려줘"라고 요청합니다.

## 고치기

| 바꿀 내용 | 방법 |
|---|---|
| **작게**: 위치, 색, 글자, 메모 | `x.drawio.png`를 draw.io에서 열어 고칩니다. 데스크톱 앱, [app.diagrams.net](https://app.diagrams.net), VS Code [Draw.io Integration](https://marketplace.visualstudio.com/items?itemName=hediet.vscode-drawio) 모두 됩니다 |
| **크게**: 서비스·틀·선 추가와 삭제, 배치 | AI에 "Redis를 빼고 Cosmos DB를 추가해 줘"처럼 요청합니다. 스펙을 고쳐서 다시 그립니다 |

- 파일 이름 끝 `.drawio.png`를 그대로 두세요. VS Code는 이 이름만 편집 도표로 엽니다.
- draw.io에서 고친 내용은 스펙에 들어가지 않습니다. 다시 그리면 파일을 덮어쓰므로, 손으로 고친 파일은 다른 이름으로 저장하세요.
- draw.io 셀 id는 YAML id와 같습니다. 손으로 고친 파일과 다시 그린 파일을 id로 맞춰 보며 고친 내용을 스펙에 옮길 수 있습니다.

## 예제

모든 그림은 [`examples`](skills/azure-arch/examples) 폴더의 YAML로 다시 그릴 수 있습니다.

### 영역 중복 3계층 웹

Front Door와 DNS는 리전 밖 에지 틀에 둡니다. 웹·앱·DB 서브넷을 가용성 영역 2개에 나눕니다.
스펙: [`web-3tier.yaml`](skills/azure-arch/examples/web-3tier.yaml)

<img src="imgs/web-3tier.png" alt="영역 중복 3계층 웹" width="640"/>

### 허브-스포크 네트워크

본사 데이터 센터에서 ExpressRoute로 허브 VNet에 연결하고, 방화벽을 지나 스포크 VNet 2개로 갑니다.
스펙: [`hub-spoke.yaml`](skills/azure-arch/examples/hub-spoke.yaml)

<img src="imgs/hub-spoke.png" alt="허브-스포크 네트워크"/>

### AKS 마이크로서비스

Front Door와 API Management를 지나 AKS로 갑니다. 데이터 서비스는 프라이빗 엔드포인트 서브넷에 둡니다.
스펙: [`aks-microservices.yaml`](skills/azure-arch/examples/aks-microservices.yaml)

<img src="imgs/aks-microservices.png" alt="AKS 마이크로서비스"/>

### 스트리밍·배치 데이터 파이프라인

장비 이벤트 스트림과 ERP 야간 복사가 Data Lake에서 만나고, Synapse를 거쳐 Power BI로 갑니다.
스펙: [`data-pipeline.yaml`](skills/azure-arch/examples/data-pipeline.yaml)

<img src="imgs/data-pipeline.png" alt="스트리밍·배치 데이터 파이프라인"/>

### 다크 테마

스펙에 `theme: dark`를 주면 네이비 배경으로 그립니다.

<img src="imgs/foundry-mlops-dark.png" alt="Microsoft Foundry MLOps, 다크 테마"/>

<details>
<summary>다른 예제의 다크 테마</summary>

<img src="imgs/web-3tier-dark.png" alt="영역 중복 3계층 웹, 다크" width="640"/>
<img src="imgs/hub-spoke-dark.png" alt="허브-스포크 네트워크, 다크"/>
<img src="imgs/aks-microservices-dark.png" alt="AKS 마이크로서비스, 다크"/>
<img src="imgs/data-pipeline-dark.png" alt="데이터 파이프라인, 다크"/>

</details>

## 직접 쓰기 (스펙과 CLI)

AI 없이 YAML을 직접 쓰고 그릴 수도 있습니다.

```yaml
title: Web app
layout: grid
nodes:
  - {id: user, label: Users, icon: "fluent:people", pos: [1, 1]}
  - {id: web, icon: "azure:app-services", sub: 웹 프런트엔드, pos: [2, 1]}
  - {id: redis, icon: "azure:redis", sub: 세션, pos: [2, 2]}
  - {id: db, icon: "azure:sql-database", sub: 주문 데이터, pos: [3, 1]}
edges:
  - {from: user, to: web, label: HTTPS 요청, back: HTML}
  - {from: web, to: db, label: SQL 쿼리, back: 결과}
  - {from: web, to: redis, label: 세션 읽기}
```

| 항목 | 하는 일 |
|---|---|
| `nodes` | 아이콘 하나. `label`을 비우면 공식 서비스 이름이 들어갑니다. 역할은 `sub`에 씁니다 |
| `groups` | 틀. `region`, `vnet`, `subnet`, `zone`, `onprem`, `edge`, `highlight`, `step` 등 |
| `edges` | 선. `label`은 가는 내용, `back`은 돌아오는 내용입니다(양쪽 화살표) |
| `layout` | `grid`(`pos: [열, 행]`으로 칸 지정, 기본), `auto`(자동 배치, Node.js 필요), `manual`(px 좌표) |

전체 필드는 [스펙 참조](skills/azure-arch/references/spec.md), 아이콘 이름은 [아이콘](skills/azure-arch/references/icons.md)에 있습니다.

<details>
<summary>CLI 명령</summary>

CLI는 스킬 폴더의 `scripts/arch.py`입니다. 설치한 스킬에서는 `~/.claude/skills/azure-arch/scripts/arch.py`
또는 `~/.copilot/skills/azure-arch/scripts/arch.py`입니다.

```bash
# 그리기: out/web-3tier.drawio.png (--svg를 주면 out/web-3tier.drawio.svg도)
python skills/azure-arch/scripts/arch.py render skills/azure-arch/examples/web-3tier.yaml -o out/web-3tier

# 검사
python skills/azure-arch/scripts/arch.py check skills/azure-arch/examples/web-3tier.yaml

# 아이콘 검색 (azure: / fluent: 접두어로 범위 지정)
python skills/azure-arch/scripts/arch.py icons "front door"
python skills/azure-arch/scripts/arch.py icons fluent:person

# 런타임 설치와 수리
python skills/azure-arch/scripts/arch.py setup
```

</details>

## 업데이트

```bash
copilot plugin update azure-arch@azure-arch
claude plugin update azure-arch@azure-arch
```

`npx skills`나 `gh skill`로 설치했다면 설치 명령을 다시 실행합니다. 바뀐 Python 패키지는 다음 실행 때 자동으로 설치합니다.

## 라이선스

코드는 MIT입니다. Azure Architecture Icons는 Microsoft 약관에 따라 아키텍처 도표와 문서에 쓸 수 있습니다.
Fluent UI System Icons는 MIT, elkjs는 EPL-2.0입니다. draw.io는 이 프로젝트에 포함되지 않고, 결과 파일이 draw.io 형식을 따릅니다.
