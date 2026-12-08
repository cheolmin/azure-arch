# azure-arch YAML spec

One YAML file describes one diagram. It has top-level `Diagram` fields and three lists: `nodes`, `groups` and
`edges`. The engine reads the file once, lays the diagram out once, and draws the same layout into the PNG, the SVG
and the draw.io diagram.

Sizes are in px at scale 1. Font sizes are in px. The PNG is rendered at 2x.

## Minimal example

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

`web` has no `label`, so the engine writes the official name of the icon, "App Service", under it.

## Diagram

| Field | Default | Meaning |
|---|---|---|
| `title` | none | Title text at the top of the image. No title, no title band. |
| `theme` | `light` | `light` (white background, AWS reference look) or `dark` (navy background). |
| `size` | fit to content | `[w, h]` canvas size in px, at most 20000 a side (the PNG side, size x scale, too). Leave it out and the canvas fits the diagram plus `padding`. |
| `padding` | `24` | Space in px between the diagram and the image edge. |
| `layout` | `grid` | `grid`, `auto` or `manual`. See [Layouts](#layouts). |
| `direction` | `LR` | Main flow direction for `layout: auto`: `LR`, `RL`, `TB` or `BT`. |
| `node_style` | `icon` | Default style for every node. See [Node styles](#node-styles). |
| `icon_size` | `40` | Icon width and height in px. |
| `label_size` | `11` | Node label font size. `sub` is one step smaller. |
| `edge_label_size` | `11` | Font size of edge `label` and `back` text. |
| `node_spacing` | `36` | Gap in px between nodes in the same layer (`auto`) or cell (`grid`). |
| `layer_spacing` | `64` | Gap in px between layers (`auto`) or rows and columns (`grid`). |
| `grid_cols`, `grid_rows` | from `pos` | Number of grid columns and rows. The engine counts them from node `pos` when you leave them out. |
| `nodes` | required | List of [Node](#node). |
| `groups` | `[]` | List of [Group](#group). |
| `edges` | `[]` | List of [Edge](#edge). |

## Node

| Field | Default | Meaning |
|---|---|---|
| `id` | required | Unique id. Edges and the draw.io cell use it. Use lowercase words and hyphens. Not `0` or `1`, and no `->` or `:`. |
| `label` | service name | Text under the icon. For an `azure:` icon, leave it out and the engine writes the official service name. |
| `sub` | none | Second line under the label: the role, SKU, protocol or address range. Keep it to one short line. |
| `icon` | none | Icon ref: `azure:<name>` or `fluent:<name>`. See `icons.md`. |
| `group` | none | Id of the innermost group that holds the node. |
| `step` | none | Step number drawn under the label in bold accent text, for example `"③"` or `"(ii)"`. |
| `pos` | none | `[col, row]` for `layout: grid` (1-based cells; `2.5` sits between cells). `[x, y]` px for `layout: manual` (top-left of the node box). |
| `style` | `node_style` | See [Node styles](#node-styles). |
| `color` | theme accent | Accent color for `box`, `pill` and `step` nodes, as `"#RRGGBB"`. |
| `w`, `h` | from content | Box width and height in px. `w` also sets the label wrap width. |

### Node styles

| Style | Draws | Use for |
|---|---|---|
| `icon` | Icon, label under it, `sub` under the label | Azure services, users and devices. The default. |
| `box` | Rounded box with label and `sub` | A component that has no icon, for example "Order API". |
| `pill` | Rounded pill with one line of text | Short tags, for example a protocol or a queue name. |
| `step` | Dashed box: bold title, `sub`, `step` number | A processing stage inside a `style: step` group. |
| `dot` | Small filled circle | A junction or an external endpoint. |
| `text` | Text only, no border | A free note. Prefer edge `label` and node `sub`. |
| `decision` | Diamond with label | A branch in a flow. |

## Group

| Field | Default | Meaning |
|---|---|---|
| `id` | required | Unique id. Nodes and child groups point at it. |
| `label` | none | Frame title, drawn in the top-left corner next to the badge icon. Keep it short. |
| `icon` | from `style` | Badge icon in the top-left corner. `region`, `vnet` and `subnet` get a default badge. |
| `parent` | none | Id of the group that holds this group. |
| `style` | `boundary` | See [Group styles](#group-styles). |
| `step` | none | Step number for a `step` group, drawn next to the centred title. |
| `align` | `left` | Title alignment: `left` or `center`. `step` groups use `center`. |
| `dashed` | from `style` | `true` or `false`. Overrides the frame line of the style. |
| `box` | wrap members | `[x, y, w, h]` px. Fixed frame for `layout: manual`. |

A group wraps its member nodes and child groups, plus room for its title band and padding. Sibling groups must not
overlap. Nest them with `parent`, or give them their own rows or columns.

### Group styles

| Style | Frame | Default badge | Use for |
|---|---|---|---|
| `region` | Solid blue line | `azure:region-management` | An Azure region, for example `Korea Central`. |
| `vnet` | Solid green line | `azure:virtual-networks` | A virtual network. |
| `subnet` | Light fill, no line | `azure:subnet` | A subnet inside a VNet. |
| `zone` | Dashed blue line | none | An availability zone. |
| `onprem` | Solid gray line | `fluent:building` | An on-premises site or data center. |
| `boundary` | Solid gray line | none | A subscription, resource group or any other boundary. |
| `edge` | Dashed gray line | none | Global or edge services outside a region, for example Front Door and DNS. |
| `highlight` | Light accent fill | none | The part of the picture the reader looks at first. |
| `step` | Dashed accent line, centred bold title | none | A processing stage with numbered `step` nodes. |

Nest the frames in this order: `region`, then `vnet`, then `subnet`, then `zone` or `step`. Put PaaS services that
are outside the VNet directly in the `region` group.

## Edge

| Field | Default | Meaning |
|---|---|---|
| `from` | required | Node id or group id where the line starts. |
| `to` | required | Node id or group id where the arrow ends. |
| `label` | none | What flows from `from` to `to`, for example `HTTPS 요청`. Drawn beside the line near the source. |
| `back` | none | What returns from `to` to `from`, for example `응답`. Drawn on the other side of the same piece of line. An edge with `back` has arrowheads at both ends. |
| `style` | `solid` | `solid`, `dashed` or `dotted`. Use `dashed` for control traffic, replication or a management link. |
| `color` | theme line color | Line color as `"#RRGGBB"`. |
| `route` | `orthogonal` | `orthogonal` (right angles only) or `straight` (one straight segment). |
| `exit` | auto | Side where the line leaves `from`: `top`, `bottom`, `left` or `right`. |
| `enter` | auto | Side where the line enters `to`: `top`, `bottom`, `left` or `right`. |

Labels sit beside the line, never on it. The engine places every `label` and `back` after it draws all lines, so the
text stays clear of other lines, boxes, frames and labels. When a label finds no free place, `check` reports
`label-on-frame`. Shorten the label, or move the text into the node `sub`.

Lines from one node to several nodes (fan-out) and from several nodes to one node (fan-in) may share a trunk. Use
`exit` and `enter` to force a clean fan, for example `exit: bottom, enter: top` on each line.

## Layouts

| Layout | You give | Use when |
|---|---|---|
| `grid` | `pos: [col, row]` on each node | Most architectures: nested frames, two zones side by side, a fixed reading order. The default. |
| `auto` | Nothing. ELK layered layout places the nodes | A small branching flow with about 6 nodes or fewer and little nesting. A chain goes into one long row; use `grid` for it. |
| `manual` | `pos: [x, y]` px on each node, optional group `box` | An exact copy of an existing picture. |

### grid

- Cells are 1-based. `pos: [2, 3]` is column 2, row 3. Use `2.5` to place a node between columns 2 and 3.
- A row or column where a group starts or ends gets extra room for the title band and padding. Nested frames do not
  overlap.
- Give each sibling group its own rows or columns.
- Keep a node smaller than its cell so edge labels have room.

### auto

- `direction` sets the main flow. `LR` reads left to right.
- `node_spacing` and `layer_spacing` set the gaps. The engine scales nodes between 0.5x and 1.45x to fit `size`.
- Node `pos` is ignored.

### manual

- `pos` is the top-left of the node box (the icon on top, the label below).
- A group wraps its members, or takes the exact frame in `box`.

## Check

`arch.py check spec.yaml` reports geometry problems. Fix every `error`. Fix each `warning` that you can see in the
picture.

| Rule | Level | Problem | Fix |
|---|---|---|---|
| `node-overlap` | error | Two boxes overlap. | Move a node with `pos`. |
| `node-on-border` | error | A group frame cuts a box. | Put the node fully inside or fully outside the group. |
| `group-overlap` | error | Two frames cut each other and are not nested. | Nest them with `parent`, or move the members apart. |
| `edge-through-node` | error | A line runs through another box. | Move a node, or set `exit` and `enter`. |
| `text-overlap` | error | Two texts overlap. | Shorten one, or move a node with `pos`. |
| `text-outside` | error | A text leaves the canvas. | Give the diagram a larger `size`, or move the node inward. |
| `icon-missing` | error | An `icon` ref names no icon; a grey placeholder is drawn. | Find the name with `arch.py icons <words>`. |
| `edge-on-border` | warning | A line runs on a frame or a box border. | Change `pos`, or set `exit` and `enter`. |
| `edge-overlap` | warning | Two lines run on top of each other. | Set `exit` and `enter`, or use another row. |
| `edge-over-text` | warning | A line runs through a label or a group title. | Shorten the title, change `pos`, or set `exit` and `enter`. |
| `edge-short` | warning | A line or its arrow is too short to see. | Leave at least 32 px between the boxes. |
| `edge-hidden` | warning | An arrowhead is hidden under a box. | Leave more room between the boxes. |
| `edge-gap` | warning | A line stops before its box. | Set `exit` and `enter`, or change `pos`. |
| `edge-diagonal` | warning | A line mixes diagonal and right-angle pieces. | Use `route: orthogonal`. |
| `edge-jog` | warning | A step of less than 10 px in a line. | Put the two boxes on the same row or column. |
| `edge-detour` | warning | A line has more than 4 bends. | Put the boxes in the same row or column, or set `exit` and `enter`. |
| `edge-crossing` | warning | Lines cross. | Change the order of the nodes. |
| `label-on-frame` | warning | An edge label covers a frame line. | Shorten the label, or move it into the node `sub`. |
| `label-over-node` | warning | An edge label sits on a box. | Shorten the label, or make the straight piece of line longer. |
| `icon-label` | warning | The text under an `azure:` icon is a role, not the service name. | Set `label` to the service, or leave it out. Move the role to `sub`. |
| `edge-no-label` | warning | A line does not say what flows on it. | Set `label` (what goes from `from` to `to`) and, for a reply, `back`. |
| `canvas-aspect` | warning | The picture is wider than 3.5:1 or taller than 1:3.5. Its text gets tiny in a document or slide. | Use `layout: grid` and wrap the flow into more rows or columns with `pos`. Drop `w`. Shorten `sub` to one short line. Remove old `exit` and `enter` on moved lines. |

## Example: hub and spoke

```yaml
title: Hub-spoke 네트워크
layout: grid
groups:
  - {id: kc, label: Korea Central, style: region}
  - {id: hub, label: Hub VNet, style: vnet, parent: kc}
  - {id: spoke, label: Spoke VNet, style: vnet, parent: kc}
  - {id: onprem, label: 본사 데이터 센터, style: onprem}
nodes:
  - {id: dc, label: 사내 서버, icon: "fluent:server", group: onprem, pos: [1, 2]}
  - {id: vpn, icon: "azure:virtual-network-gateways", sub: 10.0.0.0/27, group: hub, pos: [2, 2]}
  - {id: fw, icon: "azure:firewalls", sub: Premium, group: hub, pos: [3, 2]}
  - {id: bas, icon: "azure:bastions", group: hub, pos: [3, 1]}
  - {id: aks, icon: "azure:kubernetes-services", sub: 업무 앱, group: spoke, pos: [4, 2]}
edges:
  - {from: dc, to: vpn, label: IPsec 터널}
  - {from: vpn, to: fw, label: 사내 트래픽}
  - {from: fw, to: aks, label: 허용된 요청, back: 응답}
  - {from: bas, to: aks, label: SSH, style: dashed}
```

## Example: step boxes

```yaml
title: 학습 파이프라인
layout: grid
groups:
  - {id: pipe, label: Azure ML 파이프라인, style: step, step: "②"}
nodes:
  - {id: data, icon: "azure:storage-accounts", sub: 원본 데이터, step: "①", pos: [1, 1]}
  - {id: prep, style: step, label: 데이터 준비, sub: 정제와 피처 생성, step: "(i)", group: pipe, pos: [2, 1]}
  - {id: train, style: step, label: 학습, sub: GPU 클러스터, step: "(ii)", group: pipe, pos: [2, 2]}
  - {id: reg, icon: "azure:machine-learning", sub: 모델 레지스트리, step: "③", pos: [3, 2]}
edges:
  - {from: data, to: prep, label: 학습 데이터}
  - {from: prep, to: train, label: 피처}
  - {from: train, to: reg, label: 모델, exit: right, enter: left}
```

More complete specs are in `../examples/`.
