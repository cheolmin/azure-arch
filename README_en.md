# azure-arch — Azure architecture diagram generator

azure-arch is an Agent Skill that draws Azure architecture diagrams from a YAML spec. The result looks like an AWS
reference architecture. The service name sits under each icon, and the text beside each line says what goes in and
what comes out. You can open every output file in draw.io and edit it. It works in Claude Code and GitHub Copilot CLI.
The AI writes only the spec. The engine does the layout, the line routes and the check, and gives the same result
every time.

**Current release: v0.1.0**

[한국어](README.md) · [Spec reference](skills/azure-arch/references/spec.md) ·
[Icons](skills/azure-arch/references/icons.md)

## Features

- The AWS reference architecture look: official icons, the service name under each icon, the role on a second line,
  and thin right-angle arrows.
- Flow text beside each arrow. `label` is what goes out (the request), and `back` is what comes back (the response).
  The engine keeps the text clear of lines, boxes, frames and other text.
- Nested frames: region › VNet › subnet, availability zones (dashed), on-premises sites and step boxes. Each frame
  has a badge icon in its top-left corner.
- Editable output in three files: `x.drawio.png`, `x.drawio.svg` and `x.drawio`. The PNG and the SVG carry the draw.io diagram
  inside, so draw.io opens them for editing.
- The draw.io cell ids are the YAML ids. You can compare a hand-edited file with a new render by id.
- Three layouts: `grid` (cell positions, the default), `auto` (ELK auto layout) and `manual` (px coordinates).
- Automatic check: overlapping boxes, lines through boxes, text on frames, crossings and icons without a service
  name.
- Over 700 official Azure icons, plus Fluent icons for people, devices and buildings.
- Light theme (default) and dark theme.
- No install script. The first run installs the runtime into `~/.azure-arch`. When `~/.msdeck` exists, the engine
  reuses its icons.

## Examples

<table>
<tr>
<td><img src="imgs/web-3tier.png" alt="Zone-redundant three-tier web architecture" width="450"/></td>
<td><img src="imgs/web-3tier-dark.png" alt="Zone-redundant three-tier web architecture, dark" width="450"/></td>
</tr>
<tr>
<td align="center"><em>Zone-redundant three-tier web (Azure port of the AWS reference)</em></td>
<td align="center"><em>The same diagram, dark (<code>theme: dark</code>)</em></td>
</tr>
<tr>
<td><img src="imgs/hub-spoke.png" alt="Hub-spoke network" width="450"/></td>
<td><img src="imgs/aks-microservices.png" alt="AKS microservices" width="450"/></td>
</tr>
<tr>
<td align="center"><em>Hub-spoke network with an on-premises link</em></td>
<td align="center"><em>AKS microservices</em></td>
</tr>
<tr>
<td><img src="imgs/data-pipeline.png" alt="Data pipeline" width="450"/></td>
<td></td>
</tr>
<tr>
<td align="center"><em>Data pipeline: step boxes ②(i)(ii) and flow text beside the arrows</em></td>
<td></td>
</tr>
</table>

Diagram rules (the check enforces them):

- Use Azure and Microsoft icons only (`azure:`, `fluent:`).
- Put the service name under each icon. Leave it empty and the engine writes the official name. Put the role in
  `sub`.
- Say what flows on each line. What goes out is `label`. What comes back is `back`.
- Show processing stages as dashed step boxes (`style: step`) with numbers (`step: "②"`, `"(i)"`).

## Quick start

### Requirements

- Python 3.10 or later
- Node.js (only for the auto layout, `layout: auto`)
- draw.io (only to edit): the desktop app, [app.diagrams.net](https://app.diagrams.net), or the Draw.io
  Integration extension for VS Code

### Install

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

Any agent (skills CLI):

```bash
npx skills add cheolmin/azure-arch -g
```

GitHub CLI:

```bash
gh skill install cheolmin/azure-arch azure-arch --scope user --agent github-copilot
gh skill install cheolmin/azure-arch azure-arch --scope user --agent claude-code
```

Manual install: copy the `skills/azure-arch` folder into `~/.claude/skills/` or `~/.copilot/skills/`.

**There is no install script.** The first run installs the Python packages, the Azure icons and elkjs into
`~/.azure-arch`. This happens once. When `~/.msdeck` exists, the engine reuses its icons and skips the download.

### Make your first diagram

Describe the architecture to your AI assistant (Copilot CLI, Claude Code, or another agent):

```text
Draw a three-tier web architecture on Azure.

- Save to: C:\diagrams\web-3tier
- Front Door with WAF in front, web VMSS behind Application Gateway, app VMSS behind an internal Load Balancer
- Split the web and app tiers across availability zones 1 and 2
- SQL Database for data, Redis for sessions, a Storage Account for static files
- Write what flows beside each line
```

The skill follows these steps:

1. It asks only for what is missing (region, theme, save location). It does not ask again for what you said.
2. It writes the YAML spec and finds each icon with `arch.py icons`.
3. It renders with `arch.py render`, looks at the PNG, fixes the YAML and renders again until the picture is clean.
4. It runs `arch.py check` and fixes every error and every warning that is a real defect.
5. It reports the three output files, the spec path and any warnings left.

The spec the skill writes looks like this. It is the three-tier web design from the AWS reference picture, ported to
Azure.

```yaml
title: Zone-redundant three-tier web application
theme: light
layout: grid
groups:
  - {id: edge, label: Global services, style: edge}
  - {id: kc, label: Korea Central, style: region}
  - {id: vnet, label: VNet 10.0.0.0/16, style: vnet, parent: kc}
  - {id: snet-agw, label: Gateway subnet, style: subnet, parent: vnet}
  - {id: snet-web, label: Web subnet, style: subnet, parent: vnet}
  - {id: web-z1, label: Zone 1, style: zone, parent: snet-web}
  - {id: web-z2, label: Zone 2, style: zone, parent: snet-web}
  - {id: snet-app, label: App subnet, style: subnet, parent: vnet}
  - {id: app-z1, label: Zone 1, style: zone, parent: snet-app}
  - {id: app-z2, label: Zone 2, style: zone, parent: snet-app}
nodes:
  - {id: user, label: Users, icon: "fluent:people", pos: [3, 1]}
  - {id: dns, icon: "azure:dns-zones", sub: DNS, group: edge, pos: [2, 2]}
  - {id: afd, icon: "azure:front-door-and-cdn-profiles", sub: CDN, group: edge, pos: [3, 2]}
  - {id: waf, icon: "azure:web-application-firewall-policieswaf", sub: Web application firewall, group: edge, pos: [4, 2]}
  - {id: ddos, icon: "azure:ddos-protection-plans", sub: DDoS protection, group: kc, pos: [5, 3]}
  - {id: blob, icon: "azure:storage-accounts", sub: Static files and backup, group: kc, pos: [1, 4]}
  - {id: agw, icon: "azure:application-gateways", sub: Web tier balancing, group: snet-agw, pos: [3, 4]}
  - {id: web1, icon: "azure:vm-scale-sets", sub: Web servers, group: web-z1, pos: [2, 5]}
  - {id: web2, icon: "azure:vm-scale-sets", sub: Web servers, group: web-z2, pos: [4, 5]}
  - {id: ilb, icon: "azure:load-balancers", sub: App tier balancing, group: snet-app, pos: [3, 6]}
  - {id: app1, icon: "azure:vm-scale-sets", sub: App servers, group: app-z1, pos: [2, 7]}
  - {id: app2, icon: "azure:vm-scale-sets", sub: App servers, group: app-z2, pos: [4, 7]}
  - {id: files, icon: "azure:azure-fileshares", sub: Shared storage, group: kc, pos: [1, 7]}
  - {id: redis, icon: "azure:cache-redis", sub: Session cache, group: kc, pos: [1, 8]}
  - {id: sql, icon: "azure:sql-database", sub: Zone-redundant database, group: kc, pos: [3, 8]}
edges:
  - {from: user, to: dns, label: www.contoso.com, back: Front Door address}
  - {from: user, to: afd, label: HTTPS request, back: Response}
  - {from: waf, to: afd, label: WAF policy, style: dashed}
  - {from: afd, to: blob, label: Static file request}
  - {from: afd, to: agw, label: Dynamic request}
  - {from: agw, to: web1, label: HTTP}
  - {from: agw, to: web2, label: HTTP}
  - {from: web1, to: ilb, label: API call, back: JSON}
  - {from: web2, to: ilb, label: API call, back: JSON}
  - {from: ilb, to: app1}
  - {from: ilb, to: app2}
  - {from: app1, to: files, label: File read and write}
  - {from: app1, to: redis, label: Session lookup, back: Cached value}
  - {from: app1, to: sql, label: SQL query, back: Rows}
  - {from: app2, to: sql, label: SQL query, back: Rows}
```

The full example is [`skills/azure-arch/examples/web-3tier.yaml`](skills/azure-arch/examples/web-3tier.yaml).

## Editing

You can edit a diagram in two ways. Pick one by the size of the change.

| Change | Method |
|---|---|
| Small edit: move a box, change a color, add a note, fix text | Open `x.drawio.png`, `x.drawio.svg` or `x.drawio` in draw.io and edit it there |
| Structural change: add or remove a service, a frame or a line, change the layout | Edit the YAML and render again. Ask the AI, for example "Remove Redis and add Cosmos DB" |

- Edits made in draw.io are not written back to the YAML. A new render overwrites the three output files. To keep a
  hand-edited file, save it under another name before you render again.
- Keep the `.drawio.png` and `.drawio.svg` file endings. With another ending, draw.io opens the file as a plain
  image.
- The draw.io cell ids are the YAML ids. Match the two files by id to move hand edits into the YAML.

## CLI usage

The CLI is `scripts/arch.py` in the skill folder. The examples below run from the repository root. In an installed
skill, use `~/.claude/skills/azure-arch/scripts/arch.py` or `~/.copilot/skills/azure-arch/scripts/arch.py`.

```bash
# Render: out/web-3tier.drawio.png, out/web-3tier.drawio.svg, out/web-3tier.drawio
python skills/azure-arch/scripts/arch.py render skills/azure-arch/examples/web-3tier.yaml -o out/web-3tier

# Check: overlaps, lines through boxes, text on frames, crossings, icons without a service name
python skills/azure-arch/scripts/arch.py check skills/azure-arch/examples/web-3tier.yaml

# Search icons (limit the search with the azure: or fluent: prefix)
python skills/azure-arch/scripts/arch.py icons "front door"
python skills/azure-arch/scripts/arch.py icons fluent:person

# Install or repair the runtime
python skills/azure-arch/scripts/arch.py setup
```

## YAML spec

For every field and its default, see the [spec reference](skills/azure-arch/references/spec.md).

| Item | Main fields | Meaning |
|---|---|---|
| Diagram | `title`, `theme`, `layout`, `direction`, `icon_size`, `label_size` | Settings for the whole diagram. `theme` is `light` (default) or `dark`. `layout` is `grid` (default), `auto` or `manual` |
| Node | `id`, `label`, `sub`, `icon`, `group`, `pos`, `step`, `style` | One icon. `label` is the service name (automatic when empty). `sub` is the role |
| Group | `id`, `label`, `style`, `parent`, `icon`, `step` | A frame. `style` is `region`, `vnet`, `subnet`, `zone`, `onprem`, `boundary`, `edge`, `highlight` or `step` |
| Edge | `from`, `to`, `label`, `back`, `style`, `exit`, `enter` | A line. `label` is what goes out. `back` is what comes back (arrowheads at both ends) |

For icon names, see [Icons](skills/azure-arch/references/icons.md).

## Update

```bash
copilot plugin update azure-arch@azure-arch
claude plugin update azure-arch@azure-arch
```

If you installed with `npx skills` or `gh skill`, run the same install command again. The next run installs any
changed Python packages.

## License

- Code: MIT
- Azure Architecture Icons: allowed for architecture diagrams and documentation (Microsoft terms)
- Fluent UI System Icons: MIT · elkjs: EPL-2.0
- draw.io is not part of this project. The output files use the draw.io file format.
