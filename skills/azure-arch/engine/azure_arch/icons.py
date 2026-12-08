"""Icon resolution: `azure:<name>`, `fluent:<name>` or a local .svg path.

- Azure Architecture Icons (official SVG, full colour) live in <home>/assets/azure-icons (setup downloads them).
- Fluent UI System Icons (MIT, single colour, recoloured) come from @fluentui/svg-icons or the small bundled set.
Icons are inlined into the SVG: every id and CSS class is prefixed per icon, so gradients of two icons never clash.
"""
from __future__ import annotations

import difflib
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Optional

from . import paths

ALIASES = {
    # friendly names -> azure icon file keys
    "vm": "virtual-machine", "vmss": "vm-scale-sets", "aks": "kubernetes-services", "kubernetes": "kubernetes-services",
    "app-service": "app-services", "functions": "function-apps", "function": "function-apps",
    "container-apps": "container-apps-environments", "aci": "container-instances", "acr": "container-registries",
    "sql": "sql-database", "sql-db": "sql-database", "sql-mi": "sql-managed-instance", "cosmos": "azure-cosmos-db",
    "cosmos-db": "azure-cosmos-db", "postgres": "azure-database-postgresql-server",
    "postgresql": "azure-database-postgresql-server", "mysql": "azure-database-mysql-server", "redis": "cache-redis",
    "storage": "storage-accounts", "blob": "storage-accounts", "files": "azure-fileshares", "disk": "disks",
    "managed-disk": "disks", "vnet": "virtual-networks", "nsg": "network-security-groups",
    "lb": "load-balancers", "load-balancer": "load-balancers", "appgw": "application-gateways",
    "app-gateway": "application-gateways", "front-door": "front-door-and-cdn-profiles",
    "afd": "front-door-and-cdn-profiles", "cdn": "front-door-and-cdn-profiles", "firewall": "firewalls",
    "expressroute": "expressroute-circuits", "vpn": "virtual-network-gateways",
    "vpn-gateway": "virtual-network-gateways", "dns": "dns-zones", "private-endpoint": "private-endpoints",
    "bastion": "bastions", "vwan": "virtual-wans", "key-vault": "key-vaults", "entra": "entra-managed-identities",
    "openai": "azure-openai", "foundry": "ai-foundry", "synapse": "azure-synapse-analytics",
    "data-factory": "data-factories", "service-bus": "azure-service-bus", "region": "region-management",
    "netapp": "azure-netapp-files", "batch": "batch-accounts", "spring": "azure-spring-apps", "arc": "azure-arc",
    "avs": "azure-vmware-solution", "backup": "recovery-services-vaults", "site-recovery": "recovery-services-vaults",
    "traffic-manager": "traffic-manager-profiles", "ddos": "ddos-protection-plans", "nat-gateway": "nat",
    "route-table": "route-tables", "waf": "web-application-firewall-policieswaf", "avd": "azure-virtual-desktop",
    "migrate": "azure-migrate", "nic": "network-interfaces", "pip": "public-ip-addresses",
    "aml": "azure-machine-learning", "ml": "azure-machine-learning", "devops": "azure-devops",
    "log-analytics": "log-analytics-workspaces", "event-grid": "event-grid-topics",
    "managed-identity": "managed-identities", "foundry-project": "foundry-project",
}

# icon key -> the service name written under the icon (official short name); other icons use the file name
SERVICE_NAMES = {
    "virtual-machine": "Virtual Machine", "vm-scale-sets": "VM Scale Sets",
    "kubernetes-services": "Azure Kubernetes Service", "app-services": "App Service",
    "function-apps": "Azure Functions", "container-apps-environments": "Container Apps",
    "container-instances": "Container Instances", "container-registries": "Container Registry",
    "sql-database": "Azure SQL Database", "sql-managed-instance": "SQL Managed Instance",
    "azure-cosmos-db": "Azure Cosmos DB", "cache-redis": "Azure Cache for Redis", "storage-accounts": "Storage Account",
    "disks": "Managed Disk", "virtual-networks": "Virtual Network", "network-security-groups": "Network Security Group",
    "load-balancers": "Load Balancer", "application-gateways": "Application Gateway",
    "front-door-and-cdn-profiles": "Azure Front Door", "firewalls": "Azure Firewall", "bastions": "Azure Bastion",
    "nat": "NAT Gateway", "private-endpoints": "Private Endpoint", "dns-zones": "Azure DNS",
    "public-ip-addresses": "Public IP Address", "network-interfaces": "Network Interface",
    "virtual-network-gateways": "VPN Gateway", "expressroute-circuits": "ExpressRoute", "key-vaults": "Key Vault",
    "monitor": "Azure Monitor", "application-insights": "Application Insights",
    "log-analytics-workspaces": "Log Analytics", "event-hubs": "Event Hubs", "event-grid-topics": "Event Grid",
    "azure-service-bus": "Service Bus", "data-factories": "Data Factory", "azure-machine-learning": "Azure Machine Learning",
    "azure-openai": "Azure OpenAI", "ai-foundry": "Microsoft Foundry", "azure-devops": "Azure DevOps",
    "entra-managed-identities": "Managed Identity", "managed-identities": "Managed Identity",
    "recovery-services-vaults": "Recovery Services Vault", "azure-compute-galleries": "Compute Gallery",
    "region-management": "Region", "ddos-protection-plans": "DDoS Protection",
    "web-application-firewall-policieswaf": "Web Application Firewall", "azure-fileshares": "Azure Files",
    "foundry-project": "Foundry Project", "foundry-models": "Foundry Models",
    "foundry-agent-service": "Foundry Agent Service", "api-management-services": "API Management",
}
_STOP = {"azure", "microsoft", "and", "for", "the", "of", "service", "services", "classic"}


def _norm(s: str) -> str:
    s = s.lower()
    s = re.sub(r"^\d+-icon-service-", "", s)
    s = s.replace("(", "").replace(")", "").replace("_", "-").replace(" ", "-")
    return re.sub(r"-+", "-", s).strip("-")


@lru_cache(maxsize=1)
def _azure_index() -> dict[str, Path]:
    idx: dict[str, Path] = {}
    root = paths.azure_icon_dir()
    if root is None:
        return idx
    for f in sorted(root.rglob("*.svg")):
        idx.setdefault(_norm(f.stem), f)
    return idx


@lru_cache(maxsize=1)
def _fluent_index() -> dict[str, tuple[Path, list[str]]]:
    """name -> [(dir, stems)]: the first directory that has the name wins."""
    idx: dict[str, tuple[Path, list[str]]] = {}
    for d in paths.fluent_dirs():
        if not d.exists():
            continue
        found: dict[str, list[str]] = {}
        for f in d.glob("*.svg"):
            m = re.match(r"(.+?)_(\d+)_(regular|filled|light|color)$", f.stem)
            if m:
                found.setdefault(m.group(1), []).append(f.stem)
        for name, stems in found.items():
            idx.setdefault(name, (d, stems))
    return idx


def reset_caches() -> None:
    _azure_index.cache_clear()
    _fluent_index.cache_clear()


def have_azure_icons() -> bool:
    return bool(_azure_index())


def search(query: str, limit: int = 20) -> list[str]:
    """Search Azure and Fluent icons. Accepts 'front door', 'fluent:shield', aliases."""
    raw = query.strip()
    ns = None
    if ":" in raw and raw.split(":", 1)[0].lower() in ("azure", "fluent"):
        ns, raw = raw.split(":", 1)
        ns = ns.lower()
    q = _norm(raw)
    out: list[str] = []

    def add(ref):
        if ref not in out:
            out.append(ref)

    if ns in (None, "azure"):
        az = _azure_index()
        a = ALIASES.get(q)
        if a and a in az:
            add(f"azure:{a}")
        for k in sorted((k for k in az if q in k), key=len):
            add(f"azure:{k}")
        if len(out) < limit:
            for k in difflib.get_close_matches(q, list(az), n=limit, cutoff=0.6):
                add(f"azure:{k}")
    if ns in (None, "fluent"):
        fl = _fluent_index()
        qq = q.replace("-", "_")
        if qq in fl:
            add(f"fluent:{qq}")
        for k in sorted((k for k in fl if qq in k), key=len):
            add(f"fluent:{k}")
    return out[: limit * 2]


def _resolve_azure(name: str) -> Optional[Path]:
    az = _azure_index()
    n = _norm(name)
    n = ALIASES.get(n, n)
    for cand in (n, n + "s", n.rstrip("s"), "azure-" + n):
        if cand in az:
            return az[cand]
    contains = sorted([k for k in az if n in k], key=len)
    if contains:
        return az[contains[0]]
    close = difflib.get_close_matches(n, list(az), n=1, cutoff=0.78)
    return az[close[0]] if close else None


def _azure_key(ref: str) -> Optional[str]:
    if not ref or not ref.lower().startswith("azure:"):
        return None
    p = _resolve_azure(ref.split(":", 1)[1])
    return _norm(p.stem) if p else None


def service_name(ref: str) -> Optional[str]:
    """Service name for an `azure:` icon, e.g. azure:aks -> 'Azure Kubernetes Service'."""
    key = _azure_key(ref)
    if not key:
        return None
    if key in SERVICE_NAMES:
        return SERVICE_NAMES[key]
    p = _resolve_azure(ref.split(":", 1)[1])
    words = re.sub(r"^\d+-icon-service-", "", p.stem).replace("_", "-").split("-")
    return " ".join(w for w in words if w)


def _word_tokens(s: str) -> set[str]:
    out = set()
    for w in re.findall(r"[A-Za-z][A-Za-z0-9]*", s or ""):
        w = w.lower()
        if len(w) >= 2 and w not in _STOP:
            out.add(w[:-1] if len(w) > 3 and w.endswith("s") else w)
    return out


def service_tokens(ref: str) -> set[str]:
    """Words that name the service of an `azure:` icon: its name, file name, aliases and initials."""
    key = _azure_key(ref)
    if not key:
        return set()
    toks: set[str] = set()
    for nm in (service_name(ref) or "", key.replace("-", " ")):
        toks |= _word_tokens(nm)
        words = [w for w in re.findall(r"[A-Za-z]+", nm) if w.lower() not in _STOP]
        if len(words) >= 2:
            toks.add("".join(w[0] for w in words).lower())
        toks.add("".join(w.lower() for w in words))
    for alias, target in ALIASES.items():
        if target == key:
            toks |= _word_tokens(alias.replace("-", " "))
            toks.add(alias.replace("-", ""))
    return {t for t in toks if t}


def label_names_service(label: str, ref: str) -> bool:
    """True when the first line of `label` names the service of the icon (word, alias or initials)."""
    first = re.split(r"<br>|\n", label or "")[0]
    lt = _word_tokens(first) | {w.lower() for w in re.findall(r"[A-Za-z][A-Za-z0-9]+", first)}
    st = service_tokens(ref)
    return bool(st) and bool(lt & st)


def _resolve_fluent(name: str) -> Optional[Path]:
    fl = _fluent_index()
    n = name.lower().replace("-", "_")
    variant = "regular"
    for v in ("_filled", "_regular", "_light", "_color"):
        if n.endswith(v):
            variant = v[1:]
            n = n[: -len(v)]
    entry = fl.get(n)
    if not entry:
        close = difflib.get_close_matches(n, list(fl), n=1, cutoff=0.7)
        if not close:
            return None
        entry = fl[close[0]]
    d, stems = entry
    pref = [s for s in stems if s.endswith("_" + variant)] or stems

    def size(s):
        return int(re.search(r"_(\d+)_", s).group(1))
    best = sorted(pref, key=lambda s: (abs(size(s) - 24), -size(s)))[0]
    return d / f"{best}.svg"


def _recolor(svg: str, color: str) -> str:
    color = "#" + color.lstrip("#")
    svg = re.sub(r'fill="(?!none)[^"]*"', f'fill="{color}"', svg)
    if 'fill="' not in svg.split(">", 1)[0]:
        svg = svg.replace("<svg ", f'<svg fill="{color}" ', 1)
    return svg


def path_for(ref: str) -> tuple[Optional[Path], bool]:
    """(svg path, recolourable)."""
    if ":" in ref and not re.match(r"^[a-zA-Z]:[\\/]", ref):
        ns, name = ref.split(":", 1)
        ns = ns.lower()
        if ns == "azure":
            return _resolve_azure(name), False
        if ns in ("fluent", "fl"):
            return _resolve_fluent(name), True
        if ns == "file":
            return Path(name), False
        return None, False
    p = Path(ref)
    if p.suffix.lower() == ".svg" and p.exists():
        return p, False
    return None, False


@dataclass
class IconSvg:
    inner: str                         # namespaced markup between <svg> and </svg>
    viewbox: tuple[float, float, float, float]
    raw: str                           # the full original svg text (recoloured), for draw.io
    @property
    def aspect(self) -> float:
        return self.viewbox[2] / self.viewbox[3] if self.viewbox[3] else 1.0


def _viewbox(root: str) -> tuple[float, float, float, float]:
    m = re.search(r'viewBox="\s*([\d.\-eE+]+)[ ,]+([\d.\-eE+]+)[ ,]+([\d.\-eE+]+)[ ,]+([\d.\-eE+]+)', root)
    if m:
        return tuple(float(m.group(i)) for i in range(1, 5))  # type: ignore[return-value]
    w = re.search(r'\swidth="([\d.]+)', root)
    h = re.search(r'\sheight="([\d.]+)', root)
    return 0.0, 0.0, float(w.group(1)) if w else 18.0, float(h.group(1)) if h else 18.0


def _namespace(inner: str, prefix: str) -> str:
    ids = set(re.findall(r'\bid="([^"]+)"', inner))
    for i in sorted(ids, key=len, reverse=True):
        inner = inner.replace(f'id="{i}"', f'id="{prefix}{i}"')
        inner = inner.replace(f"url(#{i})", f"url(#{prefix}{i})").replace(f"url('#{i}')", f"url('#{prefix}{i}')")
        inner = inner.replace(f'href="#{i}"', f'href="#{prefix}{i}"')
    classes: set[str] = set()
    for m in re.finditer(r'\bclass="([^"]*)"', inner):
        classes |= set(m.group(1).split())
    if classes:
        for c in sorted(classes, key=len, reverse=True):
            inner = re.sub(rf'(?<![\w-])\.{re.escape(c)}(?![\w-])', f".{prefix}{c}", inner)
        inner = re.sub(r'\bclass="([^"]*)"', lambda m: 'class="' + " ".join(prefix + c for c in m.group(1).split()) + '"', inner)
    return inner


@lru_cache(maxsize=None)
def load(ref: str, color: Optional[str], prefix: str) -> Optional[IconSvg]:
    """The icon as inlinable SVG markup; None when the icon is unknown."""
    path, recolor = path_for(ref)
    if path is None or not Path(path).exists():
        return None
    svg = Path(path).read_text(encoding="utf-8", errors="ignore")
    svg = re.sub(r"<\?xml[^>]*\?>", "", svg).strip()
    m = re.search(r"<svg\b[^>]*>", svg)
    if not m:
        return None
    if recolor and color:
        svg = _recolor(svg, color)
        m = re.search(r"<svg\b[^>]*>", svg)
    root = m.group(0)
    body = svg[m.end(): svg.rfind("</svg>")]
    body = re.sub(r"<title>.*?</title>", "", body, flags=re.S)
    inner = _namespace(body, prefix)
    if recolor and color:  # the root's fill does not survive inlining: carry it on a group
        inner = f'<g fill="#{color.lstrip("#")}">{inner}</g>'
    return IconSvg(inner, _viewbox(root), svg)
