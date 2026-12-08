# Icons

A node or group `icon` is an icon ref. Two kinds exist.

| Ref | Source | Use for |
|---|---|---|
| `azure:<name>` | Azure Architecture Icons (official, full color) | Azure products and services. |
| `fluent:<name>` | Fluent UI System Icons (MIT, one color, recolored to the theme) | People, devices, buildings, servers and other generic things. |

Do not use AWS or other vendor icons in an architecture diagram.

## How a ref resolves

- `azure:<name>`: `<name>` is the icon file name without the `NNNNN-icon-service-` prefix, in lowercase, with spaces
  and underscores turned into hyphens and parentheses removed. For example,
  `10061-icon-service-Virtual-Networks.svg` becomes `azure:virtual-networks`, and
  `10362-icon-service-Web-Application-Firewall-Policies(WAF).svg` becomes
  `azure:web-application-firewall-policieswaf`.
- `fluent:<name>`: `<name>` is the Fluent icon name in snake case, without size and style, for example
  `fluent:people` or `fluent:shield_lock`. The engine picks the 24 px regular style.

To find a ref, search:

```bash
python <skill>/scripts/arch.py icons "front door"
python <skill>/scripts/arch.py icons fluent:person
```

The icon set lives in `~/.azure-arch` (or `~/.msdeck` when it exists) after the first run. Each Azure icon file is
at `assets/azure-icons/Azure_Public_Service_Icons/Icons/<category>/<file>.svg`.

## Service names under icons

An `azure:` node without `label` shows the official service name from the table below. For an icon that is not in
the engine's name table, the text comes from the file name. When the text is not the name you want, set `label`.

## Common Azure icons

The names below match the icon files. Run `arch.py icons <query>` for the other icons.

### Compute

| Ref | Service |
|---|---|
| `azure:virtual-machine` | Virtual Machine |
| `azure:vm-scale-sets` | VM Scale Sets |
| `azure:availability-sets` | Availability Set |
| `azure:disks` | Managed Disk |
| `azure:app-services` | App Service |
| `azure:app-service-plans` | App Service Plan |
| `azure:function-apps` | Azure Functions |
| `azure:static-apps` | Static Web Apps |
| `azure:batch-accounts` | Batch |
| `azure:azure-spring-apps` | Azure Spring Apps |
| `azure:azure-virtual-desktop` | Azure Virtual Desktop |

### Containers

| Ref | Service |
|---|---|
| `azure:kubernetes-services` | Azure Kubernetes Service |
| `azure:container-apps-environments` | Container Apps |
| `azure:container-instances` | Container Instances |
| `azure:container-registries` | Container Registry |

### Networking

| Ref | Service |
|---|---|
| `azure:virtual-networks` | Virtual Network |
| `azure:subnet` | Subnet |
| `azure:network-security-groups` | Network Security Group |
| `azure:load-balancers` | Load Balancer |
| `azure:application-gateways` | Application Gateway |
| `azure:front-door-and-cdn-profiles` | Front Door |
| `azure:traffic-manager-profiles` | Traffic Manager |
| `azure:dns-zones` | DNS Zone |
| `azure:dns-private-resolver` | DNS Private Resolver |
| `azure:firewalls` | Azure Firewall |
| `azure:web-application-firewall-policieswaf` | Web Application Firewall |
| `azure:ddos-protection-plans` | DDoS Protection |
| `azure:bastions` | Azure Bastion |
| `azure:nat` | NAT Gateway |
| `azure:private-endpoints` | Private Endpoint |
| `azure:private-link` | Private Link |
| `azure:public-ip-addresses` | Public IP Address |
| `azure:network-interfaces` | Network Interface |
| `azure:route-tables` | Route Table |
| `azure:virtual-network-gateways` | VPN Gateway |
| `azure:local-network-gateways` | Local Network Gateway |
| `azure:expressroute-circuits` | ExpressRoute |
| `azure:virtual-wans` | Virtual WAN |

### Databases

| Ref | Service |
|---|---|
| `azure:sql-database` | SQL Database |
| `azure:sql-managed-instance` | SQL Managed Instance |
| `azure:azure-sql` | Azure SQL |
| `azure:azure-cosmos-db` | Azure Cosmos DB |
| `azure:azure-database-postgresql-server` | Azure Database for PostgreSQL |
| `azure:azure-database-mysql-server` | Azure Database for MySQL |
| `azure:cache-redis` | Azure Cache for Redis |
| `azure:azure-managed-redis` | Azure Managed Redis |

### Storage

| Ref | Service |
|---|---|
| `azure:storage-accounts` | Storage Account |
| `azure:azure-fileshares` | Azure Files |
| `azure:azure-netapp-files` | Azure NetApp Files |
| `azure:recovery-services-vaults` | Recovery Services Vault |
| `azure:backup-vault` | Backup Vault |

### Analytics and integration

| Ref | Service |
|---|---|
| `azure:data-factories` | Data Factory |
| `azure:azure-synapse-analytics` | Azure Synapse Analytics |
| `azure:azure-databricks` | Azure Databricks |
| `azure:azure-data-explorer-clusters` | Azure Data Explorer |
| `azure:stream-analytics-jobs` | Stream Analytics |
| `azure:power-bi-embedded` | Power BI Embedded |
| `azure:event-hubs` | Event Hubs |
| `azure:event-grid-topics` | Event Grid |
| `azure:azure-service-bus` | Service Bus |
| `azure:logic-apps` | Logic Apps |
| `azure:api-management-services` | API Management |
| `azure:app-configuration` | App Configuration |

### AI and machine learning

| Ref | Service |
|---|---|
| `azure:azure-openai` | Azure OpenAI |
| `azure:ai-foundry` | Azure AI Foundry |
| `azure:azure-machine-learning` | Azure Machine Learning |
| `azure:cognitive-search` | Azure AI Search |
| `azure:cognitive-services` | Azure AI services |
| `azure:content-safety` | Azure AI Content Safety |
| `azure:bot-services` | Azure AI Bot Service |

### Identity and security

| Ref | Service |
|---|---|
| `azure:key-vaults` | Key Vault |
| `azure:entra-managed-identities` | Managed Identity |
| `azure:users` | Users (Microsoft Entra ID) |
| `azure:groups` | Groups (Microsoft Entra ID) |
| `azure:app-registrations` | App Registration |
| `azure:enterprise-applications` | Enterprise Application |
| `azure:microsoft-defender-for-cloud` | Microsoft Defender for Cloud |
| `azure:azure-sentinel` | Microsoft Sentinel |
| `azure:application-security-groups` | Application Security Group |

### Monitoring, management and DevOps

| Ref | Service |
|---|---|
| `azure:monitor` | Azure Monitor |
| `azure:application-insights` | Application Insights |
| `azure:log-analytics-workspaces` | Log Analytics |
| `azure:alerts` | Alerts |
| `azure:azure-managed-grafana` | Azure Managed Grafana |
| `azure:policy` | Azure Policy |
| `azure:azure-arc` | Azure Arc |
| `azure:azure-devops` | Azure DevOps |
| `azure:iot-hub` | IoT Hub |

## Frame badge icons

A group draws a badge icon in its top-left corner, like the AWS Cloud and VPC badges in AWS reference
architectures. `region`, `vnet` and `subnet` groups get a default badge. Set `icon` on a group to change it or to
add one.

| Frame | Badge ref |
|---|---|
| Region (`style: region`) | `azure:region-management` (default) |
| Virtual network (`style: vnet`) | `azure:virtual-networks` (default) |
| Subnet (`style: subnet`) | `azure:subnet` (default) |
| Subscription | `azure:subscriptions` |
| Resource group | `azure:resource-groups` |
| Management group | `azure:management-groups` |
| On-premises site (`style: onprem`) | `fluent:building` (default) |
| AKS cluster | `azure:kubernetes-services` |
| App Service plan | `azure:app-service-plans` |

## Common Fluent icons

| Ref | Draws |
|---|---|
| `fluent:person` | One user |
| `fluent:people` | Users |
| `fluent:person_circle` | A signed-in user |
| `fluent:laptop` | Laptop client |
| `fluent:desktop` | Desktop client |
| `fluent:phone` | Mobile client |
| `fluent:globe` | Internet |
| `fluent:cloud` | External cloud or SaaS |
| `fluent:building` | Office or data center |
| `fluent:building_factory` | Factory or plant |
| `fluent:server` | On-premises server |
| `fluent:database` | External database |
| `fluent:document` | File or document |
| `fluent:code` | Source code |
| `fluent:bot` | Chat bot or agent |
| `fluent:shield_lock` | Security boundary |
