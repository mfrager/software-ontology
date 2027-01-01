# Hardware inventory and system specifications (`hardware:`)

**Purpose:** Model physical assets, components, system specifications, firmware, racks, datacenter placement, warranty, and inventory records.

## Classes

| Term | Subclass of | Description |
| --- | --- | --- |
| `hardware:HardwareAsset` | `core:Artifact` | Physical asset tracked in inventory. |
| `hardware:PhysicalServer` | `hardware:HardwareAsset` | Physical server. |
| `hardware:HardwareComponent` | `hardware:HardwareAsset` | Replaceable component inside a system. |
| `hardware:HardwareModel` | `core:KnowledgeObject` | Manufacturer model definition. |
| `hardware:SystemSpecification` | `core:Specification` | Required or actual specification for a system. |
| `hardware:HardwareSpecification` | `core:Specification` | Specification for one component or asset. |
| `hardware:CPU` | `hardware:HardwareComponent` | Processor. |
| `hardware:MemoryModule` | `hardware:HardwareComponent` | RAM module. |
| `hardware:StorageDevice` | `hardware:HardwareComponent` | Disk, SSD, NVMe, or other storage device. |
| `hardware:DiskDrive` | `hardware:StorageDevice` | Rotating disk drive. |
| `hardware:SolidStateDrive` | `hardware:StorageDevice` | Solid-state drive. |
| `hardware:GPU` | `hardware:HardwareComponent` | Graphics or compute accelerator. |
| `hardware:NetworkInterfaceCard` | `hardware:HardwareComponent` | Network adapter. |
| `hardware:PowerSupply` | `hardware:HardwareComponent` | Power supply unit. |
| `hardware:Motherboard` | `hardware:HardwareComponent` | Main circuit board. |
| `hardware:BaseboardManagementController` | `hardware:HardwareComponent` | Out-of-band management controller. |
| `hardware:Chassis` | `hardware:HardwareAsset` | Physical enclosure. |
| `hardware:Blade` | `hardware:HardwareAsset` | Modular server in a chassis. |
| `hardware:Rack` | `core:KnowledgeObject` | Equipment rack. |
| `hardware:Datacenter` | `core:KnowledgeObject` | Physical facility. |
| `hardware:Location` | `geo:Address` | Physical location of an asset. |
| `hardware:Peripheral` | `hardware:HardwareAsset` | Keyboard, monitor, or other attached device. |
| `hardware:Firmware` | `core:Artifact` | Firmware image or definition. |
| `hardware:FirmwareVersion` | `core:Version` | Firmware version. |
| `hardware:HardwareLifecycle` | `governance:LifecycleState` | Planned, ordered, in-service, repair, retired, or disposed. |
| `hardware:InventoryRecord` | `core:KnowledgeObject` | Inventory count or observation record. |
| `hardware:Warranty` | `core:KnowledgeObject` | Warranty coverage. |
| `hardware:SupportContract` | `contract:Contract` | Hardware support contract. |
| `hardware:CPUArchitecture` | `skos:Concept` | x86-64, ARM64, RISC-V, and similar. |
| `hardware:FormFactor` | `skos:Concept` | Rack unit, tower, blade, or other physical size. |
| `hardware:StorageInterface` | `skos:Concept` | SATA, SAS, NVMe, USB, or network storage. |
| `hardware:NetworkInterfaceType` | `skos:Concept` | Ethernet, fibre, InfiniBand, or wireless. |
| `hardware:PowerSpecification` | `hardware:HardwareSpecification` | Power draw and supply requirement. |
| `hardware:MemorySpecification` | `hardware:HardwareSpecification` | Capacity, type, and speed. |
| `hardware:StorageSpecification` | `hardware:HardwareSpecification` | Capacity, interface, and media type. |
| `hardware:CPUFeature` | `core:KnowledgeObject` | Instruction set or hardware feature such as virtualization or AES. |

## Properties

| Term | Type | Domain → Range | Description |
| --- | --- | --- | --- |
| `hardware:hasComponent` | Object | `hardware:HardwareAsset`/`hardware:HardwareModel` → `hardware:HardwareComponent` | Installed or supported component. |
| `hardware:componentOf` | Object | `hardware:HardwareComponent` → `hardware:HardwareAsset` | Parent asset. |
| `hardware:installedIn` | Object | `hardware:HardwareComponent`/`hardware:HardwareAsset` → `hardware:HardwareAsset`/`hardware:Rack`/`hardware:Datacenter` | Physical placement. |
| `hardware:locatedIn` | Object | `hardware:HardwareAsset`/`hardware:Rack` → `hardware:Location`/`hardware:Datacenter` | Location. |
| `hardware:hasModel` | Object | `hardware:HardwareAsset` → `hardware:HardwareModel` | Model. |
| `hardware:manufacturer` | Object | `hardware:HardwareModel`/`hardware:HardwareAsset` → `prov:Agent` | Manufacturer. |
| `hardware:modelNumber` | Datatype | `hardware:HardwareModel` → `xsd:string` | Model number. |
| `hardware:serialNumber` | Datatype | `hardware:HardwareAsset` → `xsd:string` | Serial number. |
| `hardware:assetTag` | Datatype | `hardware:HardwareAsset` → `xsd:string` | Inventory tag. |
| `hardware:hasSystemSpecification` | Object | `hardware:HardwareAsset` → `hardware:SystemSpecification` | System specification. |
| `hardware:hasComponentSpecification` | Object | `hardware:HardwareAsset`/`hardware:HardwareComponent` → `hardware:HardwareSpecification` | Component specification. |
| `hardware:cpuArchitecture` | Object | `hardware:SystemSpecification`/`hardware:CPU` → `hardware:CPUArchitecture` | CPU architecture. |
| `hardware:cpuCoreCount` | Datatype | `hardware:SystemSpecification`/`hardware:CPU` → `xsd:integer` | Core count. |
| `hardware:cpuThreadCount` | Datatype | `hardware:SystemSpecification`/`hardware:CPU` → `xsd:integer` | Thread count. |
| `hardware:clockSpeed` | Datatype | `hardware:SystemSpecification`/`hardware:CPU` → `xsd:string` | Clock speed. |
| `hardware:memoryCapacity` | Object | `hardware:SystemSpecification`/`hardware:MemoryModule` → `measure:Quantity` | Memory capacity. |
| `hardware:memoryType` | Datatype | `hardware:MemoryModule`/`hardware:MemorySpecification` → `xsd:string` | DDR4, DDR5, ECC, and similar. |
| `hardware:storageCapacity` | Object | `hardware:SystemSpecification`/`hardware:StorageDevice` → `measure:Quantity` | Storage capacity. |
| `hardware:storageInterface` | Object | `hardware:StorageDevice` → `hardware:StorageInterface` | Storage interface. |
| `hardware:hasGPU` | Object | `hardware:HardwareAsset`/`hardware:SystemSpecification` → `hardware:GPU` | GPU. |
| `hardware:hasNIC` | Object | `hardware:HardwareAsset` → `hardware:NetworkInterfaceCard` | Network adapter. |
| `hardware:macAddress` | Datatype | `hardware:NetworkInterfaceCard` → `xsd:string` | MAC address. |
| `hardware:nicType` | Object | `hardware:NetworkInterfaceCard` → `hardware:NetworkInterfaceType` | Interface type. |
| `hardware:powerCapacity` | Object | `hardware:PowerSupply`/`hardware:PowerSpecification` → `measure:Quantity` | Power capacity or draw. |
| `hardware:formFactor` | Object | `hardware:HardwareAsset`/`hardware:HardwareModel` → `hardware:FormFactor` | Physical form factor. |
| `hardware:rackUnit` | Datatype | `hardware:HardwareAsset`/`hardware:Rack` → `xsd:decimal` | Rack units used or available. |
| `hardware:rackPosition` | Datatype | `hardware:HardwareAsset` → `xsd:string` | Position in rack. |
| `hardware:hasFirmware` | Object | `hardware:HardwareAsset`/`hardware:HardwareComponent` → `hardware:Firmware`/`hardware:FirmwareVersion` | Firmware. |
| `hardware:firmwareVersion` | Object | `hardware:Firmware`/`hardware:HardwareAsset` → `hardware:FirmwareVersion`/`core:Version` | Firmware version. |
| `hardware:hasCPUFeature` | Object | `hardware:CPU`/`hardware:SystemSpecification` → `hardware:CPUFeature` | CPU feature. |
| `hardware:hasLifecycleState` | Object | `hardware:HardwareAsset` → `hardware:HardwareLifecycle` | Lifecycle state. |
| `hardware:purchasedAt` | Datatype | `hardware:HardwareAsset` → `xsd:date` | Purchase date. |
| `hardware:inServiceAt` | Datatype | `hardware:HardwareAsset` → `xsd:date` | Start of service date. |
| `hardware:retiredAt` | Datatype | `hardware:HardwareAsset` → `xsd:date` | Retirement date. |
| `hardware:hasWarranty` | Object | `hardware:HardwareAsset` → `hardware:Warranty` | Warranty. |
| `hardware:warrantyUntil` | Datatype | `hardware:Warranty` → `xsd:date` | Warranty end date. |
| `hardware:hasSupportContract` | Object | `hardware:HardwareAsset` → `hardware:SupportContract` | Support contract. |
| `hardware:hasInventoryRecord` | Object | `hardware:HardwareAsset`/`hardware:Datacenter`/`hardware:Rack` → `hardware:InventoryRecord` | Inventory record. |
| `hardware:inventoryQuantity` | Datatype | `hardware:InventoryRecord` → `xsd:integer` | Observed count. |
| `hardware:inventoryObservedAt` | Datatype | `hardware:InventoryRecord` → `xsd:dateTime` | Observation time. |
| `hardware:healthStatus` | Datatype | `hardware:HardwareAsset` → `xsd:string` | Healthy, degraded, failed, or unknown. |
| `hardware:hostsVirtualMachine` | Object | `hardware:PhysicalServer` → `runtime:RuntimeInstance`/`deploy:Node` | Hosted runtime. |
