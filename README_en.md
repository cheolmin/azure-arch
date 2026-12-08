# azure-arch — Azure architecture diagram generator

azure-arch is an Agent Skill that draws Azure architecture diagrams from a YAML spec.
The service name sits under each icon, and the text beside each line says what goes in and
what comes out. The output is one PNG file, and you can open it in draw.io and edit it. It works in Claude Code and GitHub Copilot CLI.
The AI writes only the spec. The engine does the layout, the line routes and the check, and gives the same result
every time.

**Current release: v0.2.2**

[한국어](README.md) · [Spec reference](skills/azure-arch/references/spec.md) ·
[Icons](skills/azure-arch/references/icons.md)

## Features

- Official icons, the service name under each icon, the role on a second line, and thin right-angle arrows.
- Flow text beside each arrow. `label` is what goes out (the request), and `back` is what comes back (the response).
  The engine keeps the text clear of lines, boxes, frames and other text.
- Nested frames: region › VNet › subnet, availability zones (dashed), on-premises sites and step boxes. Each frame
  has a badge icon in its top-left corner.
- Editable output in one file: `x.drawio.png`. Paste it anywhere as an image. It carries the draw.io diagram inside, so
  draw.io opens it for editing. Add `--svg` for a vector `x.drawio.svg` that is also editable.
- The draw.io cell ids are the YAML ids. You can compare a hand-edited file with a new render by id.
- Three layouts: `grid` (cell positions, the default), `auto` (ELK auto layout) and `manual` (px coordinates).
- Automatic check: overlapping boxes, lines through boxes, text on frames, crossings and icons without a service
  name.
- Over 700 official Azure icons, plus Fluent icons for people, devices and buildings.
- Light theme (default) and dark theme.

## Examples

<table>
<tr>
<td><img src="imgs/foundry-mlops.png" alt="Microsoft Foundry MLOps" width="450"/></td>
<td><img src="imgs/foundry-mlops-dark.png" alt="Microsoft Foundry MLOps, dark" width="450"/></td>
</tr>
<tr>
<td align="center"><em>Microsoft Foundry MLOps: data prep → training → deployment → monitoring → retraining</em></td>
<td align="center"><em>Same diagram, dark (<code>theme: dark</code>)</em></td>
</tr>
<tr>
<td><img src="imgs/web-3tier.png" alt="Zone-redundant three-tier web architecture" width="450"/></td>
<td><img src="imgs/hub-spoke.png" alt="Hub-spoke network" width="450"/></td>
</tr>
<tr>
<td align="center"><em>Zone-redundant three-tier web</em></td>
<td align="center"><em>Hub-spoke network with an on-premises link</em></td>
</tr>
<tr>
<td><img src="imgs/aks-microservices.png" alt="AKS microservices" width="450"/></td>
<td><img src="imgs/data-pipeline.png" alt="Data pipeline" width="450"/></td>
</tr>
<tr>
<td align="center"><em>AKS microservices</em></td>
<td align="center"><em>Data pipeline: step boxes and flow text beside the arrows</em></td>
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

### Make your first diagram

Describe the architecture to your AI assistant (Copilot CLI, Claude Code, or another agent) in plain words:

```text
Draw an MLOps architecture on Microsoft Foundry, from data prep through training, deployment, monitoring and retraining.
```

The example images are drawn from [`skills/azure-arch/examples/*.yaml`](skills/azure-arch/examples). The same prompt gives a similar picture, but its layout and wording depend on the AI.

The skill follows these steps:

1. It asks only for what is missing (save location, theme). It does not ask again for what you said.
2. It picks the services and flows and writes the YAML spec, with what flows on each line.
3. It looks at the rendered PNG, and fixes the spec and renders again when something overlaps or is cut off.
4. When the checks pass, it reports the output PNG file and the spec path.

The more you say, the closer the picture gets. For example:

```text
Draw a three-tier web architecture on Azure. Front Door with WAF in front, web and app VMSS across two availability zones.
SQL Database for data, Redis for sessions.
```

See the [`examples`](skills/azure-arch/examples) folder and the [spec reference](skills/azure-arch/references/spec.md) for what the spec looks like.

## Editing

You can edit a diagram in two ways. Pick one by the size of the change.

| Change | Method |
|---|---|
| Small edit: move a box, change a color, add a note, fix text | Open `x.drawio.png` in draw.io (desktop app, app.diagrams.net, VS Code Draw.io Integration) and edit it there. Keep the `.drawio.png` ending: VS Code needs it |
| Structural change: add or remove a service, a frame or a line, change the layout | Edit the YAML and render again. Ask the AI, for example "Remove Redis and add Cosmos DB" |

- Edits made in draw.io are not written back to the YAML. A new render overwrites the output file. To keep a
  hand-edited file, save it under another name before you render again.
- The draw.io cell ids are the YAML ids. Match the two renders by id to move hand edits into the YAML.

## CLI usage

The CLI is `scripts/arch.py` in the skill folder. The examples below run from the repository root. In an installed
skill, use `~/.claude/skills/azure-arch/scripts/arch.py` or `~/.copilot/skills/azure-arch/scripts/arch.py`.

```bash
# Render: out/web-3tier.drawio.png (add --svg for out/web-3tier.drawio.svg too)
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
