# Network specifications (`network:`)

**Purpose:** Model networks, segments, addresses, routes, DNS, interfaces, firewall rules, load balancing, service mesh, ingress, egress, and performance specifications.

## Classes

| Term | Subclass of | Description |
| --- | --- | --- |
| `network:Network` | `core:Artifact` | A logical or physical network. |
| `network:NetworkSpecification` | `core:Specification` | Required network design or configuration. |
| `network:NetworkSegment` | `core:KnowledgeObject` | Isolated network segment. |
| `network:NetworkZone` | `skos:Concept` | Public, private, DMZ, management, or data zone. |
| `network:Subnet` | `core:KnowledgeObject` | IP subnet. |
| `network:VLAN` | `core:KnowledgeObject` | Virtual LAN. |
| `network:CIDRBlock` | `core:KnowledgeObject` | IP address range in CIDR notation. |
| `network:IPAddress` | `core:KnowledgeObject` | Individual IPv4 or IPv6 address. |
| `network:IPRange` | `core:KnowledgeObject` | Range of IP addresses. |
| `network:MACAddress` | `core:KnowledgeObject` | Layer-two address. |
| `network:NetworkInterface` | `core:KnowledgeObject` | Logical or physical network interface. |
| `network:Port` | `core:KnowledgeObject` | Transport port definition. |
| `network:Endpoint` | `core:KnowledgeObject` | Addressable network endpoint. |
| `network:Route` | `core:KnowledgeObject` | Route to a destination network. |
| `network:RoutingTable` | `core:KnowledgeObject` | Collection of routes. |
| `network:DNSZone` | `core:KnowledgeObject` | DNS zone. |
| `network:DNSRecord` | `core:KnowledgeObject` | A, AAAA, CNAME, MX, TXT, or other record. |
| `network:FirewallRule` | `security:SecurityControl` | Rule that allows or denies traffic. |
| `network:ACLRule` | `network:FirewallRule` | Access control list entry. |
| `network:LoadBalancer` | `deploy:InfrastructureResource` | Traffic load balancer. |
| `network:ReverseProxy` | `deploy:InfrastructureResource` | Reverse proxy. |
| `network:ServiceMesh` | `core:Artifact` | Service-to-service network layer. |
| `network:Ingress` | `core:KnowledgeObject` | Inbound traffic configuration. |
| `network:Egress` | `core:KnowledgeObject` | Outbound traffic configuration. |
| `network:VPN` | `core:KnowledgeObject` | Virtual private network. |
| `network:Tunnel` | `core:KnowledgeObject` | Encrypted or logical tunnel. |
| `network:TopologyLink` | `core:KnowledgeObject` | Physical or logical link between network nodes. |
| `network:NetworkProtocolSpec` | `technology:Standard` | Protocol definition and version. |
| `network:Bandwidth` | `measure:Quantity` | Link or interface bandwidth. |
| `network:LatencySpecification` | `core:Constraint` | Latency requirement for a path. |
| `network:QoSClass` | `skos:Concept` | Traffic priority class. |
| `network:NetworkPolicy` | `core:Constraint` | Network-level policy. |
| `network:DNSResolver` | `core:Artifact` | DNS resolver service. |
| `network:NATRule` | `core:KnowledgeObject` | Network address translation rule. |

## Properties

| Term | Type | Domain → Range | Description |
| --- | --- | --- | --- |
| `network:hasSegment` | Object | `network:Network` → `network:NetworkSegment` | Network segment. |
| `network:hasSubnet` | Object | `network:Network`/`network:NetworkSegment` → `network:Subnet` | Subnet. |
| `network:inVLAN` | Object | `network:Subnet`/`network:NetworkInterface` → `network:VLAN` | VLAN membership. |
| `network:hasCIDR` | Object | `network:Subnet`/`network:CIDRBlock` → `network:CIDRBlock` | CIDR block. |
| `network:cidrNotation` | Datatype | `network:CIDRBlock` → `xsd:string` | CIDR notation. |
| `network:hasIPAddress` | Object | `network:Subnet`/`network:NetworkInterface`/`network:Endpoint` → `network:IPAddress` | IP address. |
| `network:ipAddressValue` | Datatype | `network:IPAddress` → `xsd:string` | Address literal. |
| `network:hasNetworkInterface` | Object | `hardware:PhysicalServer`/`hardware:NetworkInterfaceCard`/`runtime:RuntimeInstance` → `network:NetworkInterface` | Interface. |
| `network:usesMACAddress` | Object | `network:NetworkInterface`/`hardware:NetworkInterfaceCard` → `network:MACAddress` | MAC address. |
| `network:connectsTo` | Object | `network:NetworkInterface`/`network:Endpoint`/`network:TopologyLink` → `network:Endpoint`/`network:TopologyLink` | Connection. |
| `network:hasEndpoint` | Object | `network:Network`/`api:APIService`/`runtime:RuntimeService` → `network:Endpoint` | Endpoint. |
| `network:endpointPort` | Object | `network:Endpoint` → `network:Port` | Port. |
| `network:portNumber` | Datatype | `network:Port` → `xsd:integer` | Port number. |
| `network:usesProtocol` | Object | `network:Endpoint`/`network:Port`/`network:FirewallRule` → `network:NetworkProtocolSpec`/`technology:Protocol` | Protocol. |
| `network:hasRoute` | Object | `network:RoutingTable` → `network:Route` | Route. |
| `network:routeDestination` | Object | `network:Route` → `network:CIDRBlock`/`network:Subnet` | Destination. |
| `network:routeNextHop` | Object | `network:Route` → `network:Endpoint`/`network:IPAddress`/`network:NetworkInterface` | Next hop. |
| `network:hasRoutingTable` | Object | `network:Network`/`network:NetworkSegment` → `network:RoutingTable` | Routing table. |
| `network:hasDNSRecord` | Object | `network:DNSZone` → `network:DNSRecord` | DNS record. |
| `network:dnsName` | Datatype | `network:DNSRecord` → `xsd:string` | Record name. |
| `network:dnsValue` | Datatype | `network:DNSRecord` → `xsd:string` | Record value. |
| `network:dnsRecordType` | Datatype | `network:DNSRecord` → `xsd:string` | Record type. |
| `network:hasFirewallRule` | Object | `network:NetworkSegment`/`network:NetworkPolicy`/`deploy:Gateway` → `network:FirewallRule` | Firewall rule. |
| `network:firewallAction` | Datatype | `network:FirewallRule` → `xsd:string` | Allow or deny. |
| `network:sourceAddress` | Object | `network:FirewallRule` → `network:CIDRBlock`/`network:IPAddress`/`network:NetworkSegment` | Source. |
| `network:destinationAddress` | Object | `network:FirewallRule` → `network:CIDRBlock`/`network:IPAddress`/`network:NetworkSegment` | Destination. |
| `network:hasNetworkZone` | Object | `network:NetworkSegment` → `network:NetworkZone` | Zone. |
| `network:hasLoadBalancer` | Object | `network:Network`/`runtime:RuntimeService` → `network:LoadBalancer` | Load balancer. |
| `network:loadBalancesTo` | Object | `network:LoadBalancer` → `network:Endpoint`/`runtime:RuntimeService` | Backend target. |
| `network:usesServiceMesh` | Object | `core:Artifact`/`deploy:Cluster` → `network:ServiceMesh` | Service mesh. |
| `network:hasIngress` | Object | `network:Network`/`deploy:Gateway` → `network:Ingress` | Ingress. |
| `network:hasEgress` | Object | `network:Network`/`deploy:Gateway` → `network:Egress` | Egress. |
| `network:hasVPN` | Object | `network:Network`/`hardware:Datacenter` → `network:VPN` | VPN. |
| `network:usesTunnel` | Object | `network:VPN`/`network:TopologyLink` → `network:Tunnel` | Tunnel. |
| `network:hasTopologyLink` | Object | `network:Network` → `network:TopologyLink` | Link. |
| `network:linkFrom` | Object | `network:TopologyLink` → `network:Endpoint`/`hardware:NetworkInterfaceCard` | Link source. |
| `network:linkTo` | Object | `network:TopologyLink` → `network:Endpoint`/`hardware:NetworkInterfaceCard` | Link target. |
| `network:bandwidthValue` | Object | `network:TopologyLink`/`network:NetworkInterface` → `network:Bandwidth`/`measure:Quantity` | Bandwidth. |
| `network:hasLatencySpecification` | Object | `network:Network`/`network:TopologyLink`/`api:Operation` → `network:LatencySpecification` | Latency requirement. |
| `network:latencyValue` | Datatype | `network:LatencySpecification` → `xsd:duration` | Latency value. |
| `network:qosClass` | Object | `network:Endpoint`/`network:NetworkPolicy` → `network:QoSClass` | QoS class. |
| `network:hasNetworkPolicy` | Object | `core:Artifact`/`network:Network` → `network:NetworkPolicy` | Network policy. |
| `network:hasNATRule` | Object | `network:Network`/`deploy:Gateway` → `network:NATRule` | NAT rule. |
