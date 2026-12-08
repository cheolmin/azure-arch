"""The YAML spec as typed models. Parsed once at the boundary; the rest of the engine trusts these types."""
from __future__ import annotations

from pathlib import Path
from typing import Literal, Optional, Union

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError

Num = Union[int, float]
NodeStyle = Literal["icon", "box", "pill", "dot", "text", "decision", "step"]
GroupStyle = Literal["region", "vnet", "subnet", "zone", "onprem", "boundary", "edge", "highlight", "step"]


class SpecError(ValueError):
    """The spec is not valid. The message names the field or id and says what to change."""


class M(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Node(M):
    id: str
    label: Optional[str] = Field(None, description="Icon nodes: the SERVICE name under the icon (defaults to the "
                                 "azure: icon's service name); the role goes to `sub`")
    sub: Optional[str] = Field(None, description="Second line under the label: role, SKU, qualifier")
    icon: Optional[str] = None
    group: Optional[str] = None
    step: Optional[str] = Field(None, description="Step number shown with the node, e.g. '1' or '2(ii)'")
    pos: Optional[list[Num]] = Field(None, description="[col,row] for layout=grid or [x,y] px for layout=manual")
    style: Optional[NodeStyle] = None
    color: Optional[str] = None
    w: Optional[Num] = None
    h: Optional[Num] = None


class Group(M):
    id: str
    label: Optional[str] = None
    icon: Optional[str] = Field(None, description="Badge icon at the frame's top-left corner (region, vnet, subnet "
                                "and onprem get a default)")
    parent: Optional[str] = None
    style: GroupStyle = "boundary"
    step: Optional[str] = None
    align: Optional[Literal["left", "center"]] = None
    dashed: Optional[bool] = None
    color: Optional[str] = Field(None, description="Frame line and title colour (overrides the style's colour)")
    box: Optional[list[Num]] = Field(None, description="Manual [x,y,w,h] px (layout=manual)")


class Edge(M):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)
    src: str = Field(alias="from")
    dst: str = Field(alias="to")
    label: Optional[str] = Field(None, description="Flow from `from` to `to`")
    back: Optional[str] = Field(None, description="Flow from `to` back to `from` (arrowheads at both ends)")
    style: Literal["solid", "dashed", "dotted"] = "solid"
    color: Optional[str] = None
    route: Literal["orthogonal", "straight"] = "orthogonal"
    exit: Optional[Literal["top", "bottom", "left", "right"]] = None
    enter: Optional[Literal["top", "bottom", "left", "right"]] = None


class Diagram(M):
    title: Optional[str] = None
    theme: Literal["light", "dark"] = "light"
    size: Optional[list[Num]] = Field(None, description="[w, h] canvas px; default: fit to the content")
    padding: Num = 24
    layout: Literal["auto", "grid", "manual"] = "grid"
    direction: Literal["LR", "TB", "RL", "BT"] = "LR"
    node_style: Literal["icon", "box", "pill"] = "icon"
    icon_size: Num = 48
    label_size: Num = 13
    edge_label_size: Num = 12
    node_spacing: Num = 36
    layer_spacing: Num = 64
    grid_cols: Optional[int] = None
    grid_rows: Optional[int] = None
    nodes: list[Node]
    groups: list[Group] = []
    edges: list[Edge] = []


MAX_SIZE = 20000  # px a side; larger pixmaps fail in resvg or take minutes


def _bad_id(i: str) -> bool:
    """draw.io uses cells '0' and '1' as roots; line cells are '<from>-><to>' and '<line>:<label>'."""
    return i in ("0", "1") or "->" in i or ":" in i


def _check_refs(d: Diagram) -> None:
    if not d.nodes:
        raise SpecError("nodes: the list is empty; add at least one node")
    nids = [n.id for n in d.nodes]
    gids = [g.id for g in d.groups]
    for kind, ids in (("node", nids), ("group", gids)):
        bad = next((i for i in ids if _bad_id(i)), None)
        if bad is not None:
            raise SpecError(f"{kind} id '{bad}' is not allowed: '0' and '1' are draw.io root cells and '->' and ':' "
                            "mark line ids; use letters, digits and hyphens")
        dup = {i for i in ids if ids.count(i) > 1}
        if dup:
            raise SpecError(f"duplicate {kind} id '{sorted(dup)[0]}'")
    both = set(nids) & set(gids)
    if both:
        raise SpecError(f"id '{sorted(both)[0]}' is used by a node and a group; ids must be unique")
    gset, known = set(gids), set(nids) | set(gids)
    for n in d.nodes:
        if n.group and n.group not in gset:
            raise SpecError(f"node '{n.id}' refers to unknown group '{n.group}'")
    for g in d.groups:
        if g.parent and g.parent not in gset:
            raise SpecError(f"group '{g.id}' refers to unknown parent group '{g.parent}'")
    gm = {g.id: g for g in d.groups}
    for g in d.groups:
        seen, cur = set(), g.id
        while cur:
            if cur in seen:
                raise SpecError(f"group '{g.id}' is its own ancestor (parent loop)")
            seen.add(cur)
            cur = gm[cur].parent
    filled: set[str] = set()
    for start in [n.group for n in d.nodes] + [g.id for g in d.groups if g.box]:
        cur = start  # a member fills its group and every group above it
        while cur:
            filled.add(cur)
            cur = gm[cur].parent
    for e in d.edges:
        for k in (e.src, e.dst):
            if k not in known:
                raise SpecError(f"edge {e.src} -> {e.dst} refers to unknown node/group '{k}'")
            if k in gset and k not in filled:
                raise SpecError(f"edge {e.src} -> {e.dst}: group '{k}' has no nodes; put a node in it "
                                f"(group: {k}) or point the edge at a node")
        if e.src == e.dst:
            raise SpecError(f"edge {e.src} -> {e.dst} starts and ends at '{e.src}'; point it at another node")
    if d.layout == "manual":
        for n in d.nodes:
            if not n.pos or len(n.pos) != 2:
                raise SpecError(f"layout manual needs pos [x, y] on node '{n.id}'")
    if d.layout == "grid":
        for n in d.nodes:
            if n.pos is not None and (len(n.pos) != 2 or min(n.pos) < 1):
                raise SpecError(f"node '{n.id}': pos {n.pos} must be [col, row], two numbers of 1 or more")
    if d.size is not None and (len(d.size) != 2 or min(d.size) <= 0):
        raise SpecError("size must be [width, height] in px")
    if d.size is not None and max(d.size) > MAX_SIZE:
        raise SpecError(f"size {d.size} is too large: each side must be at most {MAX_SIZE} px")


def parse(data: dict) -> Diagram:
    if not isinstance(data, dict):
        raise SpecError("the spec must be a YAML mapping with a `nodes:` list")
    try:
        d = Diagram.model_validate(data)
    except ValidationError as e:
        lines = []
        for err in e.errors():
            loc = ".".join(str(p) for p in err["loc"])
            lines.append(f"{loc}: {err['msg']}")
        raise SpecError("invalid spec: " + "; ".join(lines)) from None
    _check_refs(d)
    return d


def load(spec: Union[Diagram, dict, str, Path]) -> Diagram:
    """A Diagram, a dict, or a path to a YAML file."""
    if isinstance(spec, Diagram):
        _check_refs(spec)
        return spec
    if isinstance(spec, dict):
        return parse(spec)
    path = Path(spec)
    if not path.exists():
        raise SpecError(f"spec file not found: {path}")
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as e:
        raise SpecError(f"{path.name} is not valid YAML: {e}") from None
    return parse(data)
