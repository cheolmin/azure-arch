---
name: azure-arch
description: |
  Draw Azure architecture diagrams that look like AWS reference architectures (official service icon, service name
  under it, role on a second line, nested region / VNet / subnet frames, thin right-angle arrows with flow text beside
  them) from a YAML spec, and keep them editable. One render writes one file, x.drawio.png: an image you can paste anywhere that
  also opens as an editable diagram in draw.io. Auto layout, line routing and a geometry check come from the engine. Use for
  "아키텍처 그려줘", "Azure 구성도", "아키텍처 다이어그램", "구성도 이미지", "draw.io로 그려줘",
  "architecture diagram", "Azure diagram", "reference architecture", "draw.io".
license: MIT
metadata:
  version: "0.2.2"
---

# azure-arch

The engine owns layout, line routing, label placement and the geometry check. You own the content and the YAML spec.
Do not place coordinates by hand in draw.io XML or draw with another tool. Write or patch the spec and render again.

In this file, `<skill>` is the folder that holds this SKILL.md, for example `~/.claude/skills/azure-arch` or
`~/.copilot/skills/azure-arch`.

## Runtime

Run the CLI with Python 3.10 or later:

```bash
python <skill>/scripts/arch.py <command>
```

The first call sets up `~/.azure-arch`: Python packages, the Azure icon set and elkjs (needs Node.js for
`layout: auto`). When `~/.msdeck` exists, setup reuses its icons. Run `arch.py setup` to do this step alone.

| Command | Purpose |
|---|---|
| `render spec.yaml -o out/<name>` | Write one `out/<name>.drawio.png` (the image, with the draw.io diagram inside) and print warnings. Add `--svg` for a vector `out/<name>.drawio.svg` |
| `check spec.yaml` | Run the geometry check: overlaps, lines through boxes or text, labels on frames, crossings |
| `icons <query>` | Search icon refs, for example `icons "front door"` or `icons fluent:person` |
| `setup` | Install or repair the runtime in `~/.azure-arch` |

## Loop

1. Gather the requirements. Ask only what is missing: the services, what talks to what, the regions, VNets, subnets
   and zones, the light or dark theme, and where to save the files. Do not ask again for what the user already said.
2. Write the YAML spec. Start from the closest file in `<skill>/examples/`. Find each icon with `arch.py icons`.
3. Render: `python <skill>/scripts/arch.py render spec.yaml -o out/<name>`.
4. Open `out/<name>.drawio.png` and look at it. Check that every icon has its service name, that no label sits on a
   line or a frame, that the frames nest as intended, and that the flow reads in one direction.
5. Fix the YAML, not the image, and render again. Repeat until the picture is clean.
6. Run `arch.py check spec.yaml`. Fix every error and every warning that is a real defect. When `canvas-aspect`
   shows, use `layout: grid`, wrap the flow into more rows with `pos`, drop `w` and shorten `sub`. Remove the old `exit` and
   `enter` of the lines you moved. Then run `check` again until it is gone.
7. Report the output path (`out/<name>.drawio.png`, and `.drawio.svg` with `--svg`), the spec path and any warnings you left, with the reason for each.

## Drawing rules

- Use Azure and Microsoft icons only: `azure:` for products, `fluent:` for people, devices and generic things.
- Put the service name under each icon. Leave `label` empty and the engine writes the official name of the `azure:`
  icon. Put the role in `sub`, for example `sub: 웹 서버` or `sub: 세션 캐시`. Keep `sub` to one short line.
- Give every edge a `label` that says what flows from `from` to `to`, for example `HTTPS 요청` or `학습 데이터`. Add
  `back` for what returns, for example `응답` or `결과`. An edge with `back` gets arrowheads at both ends.
- Nest the frames from large to small: `region` › `vnet` › `subnet`. Put PaaS services that sit outside the VNet in
  the region frame, and global services (Front Door, Azure DNS) outside the region frame.
- Draw availability zones as `style: zone` frames. They are dashed.
- Put processing stages in step boxes: a `style: step` group with `step: "②"`, and `style: step` nodes inside it
  with `step: "(i)"`, `"(ii)"`.
- Keep group titles short. Move details such as an address range or a SKU into a node `sub`.
- Keep the picture between about 1:3 and 3:1 (width to height); `check` warns past 3.5:1. Wrap a long flow into rows, for example 4 or 5
  nodes in a row and a second row for the next stage. A wider picture gets tiny text in a document or slide.
  `layout: auto` puts a chain in one row and ignores `pos`, so it cannot wrap. Use `layout: grid` for a chain.
- Use `layout: grid` for most architectures. It gives a fixed reading order and stable nesting. Use `layout: auto`
  for a small branching flow with about 6 nodes or fewer. Use `layout: manual` to copy an existing picture exactly.

Full field list, defaults and examples: `references/spec.md`. Icon names and frame badge icons:
`references/icons.md`.

## Fixing common problems

| What you see | Fix in the YAML |
|---|---|
| Two boxes or frames overlap | Give the nodes other `pos` cells. Give sibling groups their own rows or columns |
| A line runs through a box or a label | Set `exit` and `enter` sides on the edge, or move a node |
| An edge label has no room | Shorten it, or move the text into the node `sub` (for example `sub: HTTPS`) |
| Lines cross | Change the order of the nodes in a row or column |
| A frame title is too long | Shorten it and move the detail into a node `sub` |
| `canvas-aspect`: the picture is too wide or too tall | Use `layout: grid` and wrap the flow into more rows or columns with `pos`. Drop `w`. Shorten `sub` to one short line |

## Editing

The draw.io cell ids are the YAML ids, so a node keeps its id in both files.

- Small visual changes (move a box, recolor, add a note): open `<name>.drawio.png` in draw.io (desktop app,
  app.diagrams.net, or the VS Code Draw.io Integration extension). The same works for `<name>.drawio.svg` from `--svg`.
  Keep the `.drawio.png` ending: VS Code opens only `.drawio.png` / `.drawio.svg` as an editable diagram.
- Structural changes (add or remove a service, a frame or an edge, change the layout): edit the YAML and render
  again.
- Edits made in draw.io are not written back to the YAML. A new render overwrites the file. Before you
  render again over a hand-edited file, tell the user, and save the edited copy under another name when they want
  to keep it.

## Output

`render -o out/<name>` writes one file, `<name>.drawio.png`. Put it where the user asked. With no location given, use `out/`
next to the spec.

- `<name>.drawio.png`: the picture, with the draw.io diagram inside the PNG.
- `<name>.drawio.svg`: only with `--svg`. A vector picture, with the draw.io diagram inside the SVG.

## Additional resources

- `references/spec.md`: Diagram, Node, Group and Edge fields with defaults, layouts, styles and examples.
- `references/icons.md`: how icon refs resolve, about 70 common Azure icons by category, and frame badge icons.
- `examples/*.yaml`: complete specs for common architectures.
