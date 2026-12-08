# azure-arch

**An Agent Skill that draws Azure architecture diagrams from a plain description.**
It works in GitHub Copilot CLI and Claude Code. The output is one PNG file, and you can open it in draw.io as is and edit it.

[한국어](README.md) · [Spec reference](skills/azure-arch/references/spec.md) · [Icons](skills/azure-arch/references/icons.md) · Current release **v0.2.2**

<img src="imgs/foundry-mlops.png" alt="Microsoft Foundry MLOps architecture"/>

<p align="center"><em>Drawn from "Draw an MLOps architecture on Microsoft Foundry" · Spec: <a href="skills/azure-arch/examples/foundry-mlops.yaml"><code>examples/foundry-mlops.yaml</code></a></em></p>

## Features

| | |
|---|---|
| **Easy-to-read architecture diagrams** | Official icons, the service name under each icon, the role on a second line, thin right-angle arrows, region › VNet › subnet frames |
| **What flows on each line** | What goes out (`label`) and what comes back (`back`) beside each line, clear of lines, boxes and other text |
| **Editable output** | One `x.drawio.png` is both an image and a draw.io diagram. Paste it into a document, or open it in draw.io and edit it |
| **Same result every time** | The AI writes only the YAML spec. The engine does the layout, the line routes and the check. The same spec always gives the same picture |
| **Official icons** | 700+ official Azure icons and Fluent icons (people, devices, buildings and more) |
| **Automatic check** | Finds overlapping boxes, lines through boxes, text on frames, icons without a name and pictures wider or taller than 3.5:1, so the AI draws again |

## Get started

**1. Install.** You need Python 3.10 or later. The first run downloads the icons and packages.

```bash
# GitHub Copilot CLI
copilot plugin marketplace add cheolmin/azure-arch
copilot plugin install azure-arch@azure-arch

# Claude Code
claude plugin marketplace add cheolmin/azure-arch
claude plugin install azure-arch@azure-arch
```

<details>
<summary>Other ways to install</summary>

```bash
# Any agent (skills CLI)
npx skills add cheolmin/azure-arch -g

# GitHub CLI
gh skill install cheolmin/azure-arch azure-arch --scope user --agent github-copilot
gh skill install cheolmin/azure-arch azure-arch --scope user --agent claude-code
```

Manual install: copy the `skills/azure-arch` folder into `~/.claude/skills/` or `~/.copilot/skills/`.

</details>

**2. Ask in plain words.**

```text
Draw an MLOps architecture on Microsoft Foundry, from data prep through training, deployment, monitoring and retraining.
```

The more you say, the closer the picture gets.

```text
Draw a three-tier web architecture on Azure. Front Door with WAF in front, web and app VMSS across two availability zones.
SQL Database for data, Redis for sessions.
```

**3. Get the result.** The skill asks only for what is missing, such as the save location. Then it writes the YAML spec,
renders it, checks it, looks at the picture and fixes it. At the end it gives you one `x.drawio.png` file and the spec path.

> [!NOTE]
> The layout and wording depend on the spec the AI writes. The same prompt gives a picture like the one above, not the
> same one. To get exactly the picture above, give the AI an example YAML such as [`foundry-mlops.yaml`](skills/azure-arch/examples/foundry-mlops.yaml) and ask it to draw that spec.

## Edit

| Change | Method |
|---|---|
| **Small**: position, color, text, notes | Open `x.drawio.png` in draw.io: the desktop app, [app.diagrams.net](https://app.diagrams.net) or VS Code [Draw.io Integration](https://marketplace.visualstudio.com/items?itemName=hediet.vscode-drawio) |
| **Large**: add or remove services, frames or lines, change the layout | Ask the AI, for example "Remove Redis and add Cosmos DB". It edits the spec and renders again |

- Keep the `.drawio.png` ending. VS Code opens only this name as an editable diagram.
- Edits made in draw.io do not go back into the spec. A new render overwrites the file, so save a hand-edited file under another name.
- The draw.io cell ids are the YAML ids. Match a hand-edited file and a new render by id to move your edits into the spec.

## Examples

You can render every picture again from the YAML in the [`examples`](skills/azure-arch/examples) folder.

### Zone-redundant three-tier web

Front Door and DNS sit in an edge frame outside the region. Web, app and DB subnets are split across two availability zones.
Spec: [`web-3tier.yaml`](skills/azure-arch/examples/web-3tier.yaml)

<img src="imgs/web-3tier.png" alt="Zone-redundant three-tier web" width="640"/>

### Hub-spoke network

The headquarters data center connects to the hub VNet through ExpressRoute. Traffic goes through the firewall to two spoke VNets.
Spec: [`hub-spoke.yaml`](skills/azure-arch/examples/hub-spoke.yaml)

<img src="imgs/hub-spoke.png" alt="Hub-spoke network"/>

### AKS microservices

Requests go through Front Door and API Management to AKS. The data services sit in a private endpoint subnet.
Spec: [`aks-microservices.yaml`](skills/azure-arch/examples/aks-microservices.yaml)

<img src="imgs/aks-microservices.png" alt="AKS microservices"/>

### Streaming and batch data pipeline

Device events and the nightly ERP copy meet in the data lake, then go through Synapse to Power BI.
Spec: [`data-pipeline.yaml`](skills/azure-arch/examples/data-pipeline.yaml)

<img src="imgs/data-pipeline.png" alt="Streaming and batch data pipeline"/>

### Dark theme

Add `theme: dark` to a spec to draw it on a navy background.

<img src="imgs/foundry-mlops-dark.png" alt="Microsoft Foundry MLOps, dark theme"/>

<details>
<summary>The other examples in the dark theme</summary>

<img src="imgs/web-3tier-dark.png" alt="Zone-redundant three-tier web, dark" width="640"/>
<img src="imgs/hub-spoke-dark.png" alt="Hub-spoke network, dark"/>
<img src="imgs/aks-microservices-dark.png" alt="AKS microservices, dark"/>
<img src="imgs/data-pipeline-dark.png" alt="Data pipeline, dark"/>

</details>

## Write it yourself (spec and CLI)

You can also write the YAML yourself and render it without an AI.

```yaml
title: Web app
layout: grid
nodes:
  - {id: user, label: Users, icon: "fluent:people", pos: [1, 1]}
  - {id: web, icon: "azure:app-services", sub: Web front end, pos: [2, 1]}
  - {id: redis, icon: "azure:redis", sub: Sessions, pos: [2, 2]}
  - {id: db, icon: "azure:sql-database", sub: Order data, pos: [3, 1]}
edges:
  - {from: user, to: web, label: HTTPS request, back: HTML}
  - {from: web, to: db, label: SQL query, back: Rows}
  - {from: web, to: redis, label: Session read}
```

| Item | What it does |
|---|---|
| `nodes` | One icon. Leave `label` empty and the official service name goes in. Put the role in `sub` |
| `groups` | A frame: `region`, `vnet`, `subnet`, `zone`, `onprem`, `edge`, `highlight`, `step` and more |
| `edges` | A line. `label` is what goes out, `back` is what comes back (arrowheads at both ends) |
| `layout` | `grid` (`pos: [col, row]` cells, default), `auto` (automatic layout, needs Node.js), `manual` (px) |

Every field is in the [spec reference](skills/azure-arch/references/spec.md). Icon names are in [Icons](skills/azure-arch/references/icons.md).

<details>
<summary>CLI commands</summary>

The CLI is `scripts/arch.py` in the skill folder. In an installed skill, use `~/.claude/skills/azure-arch/scripts/arch.py`
or `~/.copilot/skills/azure-arch/scripts/arch.py`.

```bash
# Render: out/web-3tier.drawio.png (add --svg for out/web-3tier.drawio.svg too)
python skills/azure-arch/scripts/arch.py render skills/azure-arch/examples/web-3tier.yaml -o out/web-3tier

# Check
python skills/azure-arch/scripts/arch.py check skills/azure-arch/examples/web-3tier.yaml

# Search icons (limit the search with the azure: or fluent: prefix)
python skills/azure-arch/scripts/arch.py icons "front door"
python skills/azure-arch/scripts/arch.py icons fluent:person

# Install or repair the runtime
python skills/azure-arch/scripts/arch.py setup
```

</details>

## Update

```bash
copilot plugin update azure-arch@azure-arch
claude plugin update azure-arch@azure-arch
```

If you installed with `npx skills` or `gh skill`, run the install command again. The next run installs any changed Python packages.

## License

The code is MIT. Azure Architecture Icons may be used in architecture diagrams and documentation under the Microsoft terms.
Fluent UI System Icons are MIT and elkjs is EPL-2.0. draw.io is not part of this project; the output files use the draw.io format.
