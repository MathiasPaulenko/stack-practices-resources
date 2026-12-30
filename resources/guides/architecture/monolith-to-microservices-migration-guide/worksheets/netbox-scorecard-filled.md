# NetBox extraction seam scorecard — filled example — measured 2026-12-29

This is the companion worksheet after applying the measured NetBox dataset.
It is an example of how to read the numbers, not a recommendation that the
NetBox project should split itself into services.

## Candidate inventory

| Module | Business capability | Owner team | Change pressure evidence | Data owner today | Known consumers |
|---|---|---|---|---|---|
| circuits | network providers, circuits, terminations | not applicable — public project | 66 commits / 38 files in window | circuits models | dcim, ipam, tenancy-dependent UI/filter flows |
| dcim | physical devices, racks, sites, cables | not applicable — public project | 362 / 97 | dcim models | nearly every infrastructure-facing module |
| ipam | prefixes, addresses, ranges, VLANs, VRFs | not applicable — public project | 142 / 72 | ipam models | dcim, virtualization, circuits, vpn |
| tenancy | tenant ownership | not applicable — public project | 34 / 32 | tenancy models | broad incoming use across domains |
| virtualization | clusters, virtual machines, interfaces | not applicable — public project | 83 / 36 | virtualization models | dcim, ipam, tenancy |
| vpn | IKE/IPSec, tunnels, L2VPN | not applicable — public project | 44 / 30 | vpn models | ipam, tenancy, dcim |
| wireless | wireless LANs and links | not applicable — public project | 45 / 30 | wireless models | dcim, tenancy |

## Measured signals

| Module | Commits touching module | Cross-module imports out/in | Model/data relationships out/in | Internal cohesion ratio | Runtime hot paths touched |
|---|---:|---:|---:|---:|---|
| circuits | 66 | 41/18 | 9/0 | 0.590 | requires manual reading |
| dcim | 362 | 138/136 | 26/22 | 0.670 | requires manual reading |
| ipam | 142 | 71/75 | 11/19 | 0.683 | requires manual reading |
| tenancy | 34 | 17/90 | 0/30 | 0.754 | requires manual reading |
| virtualization | 83 | 86/51 | 10/4 | 0.399 | requires manual reading |
| vpn | 44 | 40/15 | 5/0 | 0.570 | requires manual reading |
| wireless | 45 | 49/27 | 7/2 | 0.500 | requires manual reading |

Raw edges: `../results/netbox-import-edges.csv` and
`../results/netbox-data-edges.csv`.

## Dependency-layer check

The static dataset does not classify runtime criticality. A manual pass over
the validation sample shows UI, API, form, filter and GraphQL edges mixed
with model-level relationships. Treat those as different layers before
making a decision.

| Module | UI/frontend | Runtime calls | Compile/build | Data ownership | Events/jobs | Cache/session |
|---|---|---|---|---|---|---|
| circuits | unclear | unclear | clear enough to inspect | owns circuit data, references dcim/tenancy | unclear | unclear |
| dcim | blocking | unclear | blocking | owns physical inventory but many modules reference it | unclear | unclear |
| ipam | unclear | unclear | unclear | owns IP data but broad incoming references | unclear | unclear |
| tenancy | unclear | unclear | unclear | owns tenant data but is depended on broadly | unclear | unclear |
| virtualization | unclear | unclear | unclear | owns VM data but reaches into dcim/ipam | unclear | unclear |
| vpn | unclear | unclear | clear enough to inspect | owns VPN data, references ipam/tenancy | unclear | unclear |
| wireless | unclear | unclear | clear enough to inspect | owns wireless data, references dcim/tenancy | unclear | unclear |

## Score the debate

| Module | Pressure percentile | Data coupling percentile | Import coupling percentile | Cohesion | Friction | Priority |
|---|---:|---:|---:|---:|---:|---:|
| circuits | 0.500 | 0.313 | 0.250 | 0.590 | 0.313 | 58.6 |
| virtualization | 0.625 | 0.500 | 0.625 | 0.399 | 0.558 | 52.6 |
| ipam | 0.750 | 0.688 | 0.750 | 0.683 | 0.632 | 52.5 |
| wireless | 0.375 | 0.313 | 0.375 | 0.500 | 0.369 | 48.7 |
| dcim | 0.875 | 0.875 | 0.875 | 0.670 | 0.766 | 45.2 |
| vpn | 0.250 | 0.125 | 0.125 | 0.570 | 0.186 | 45.1 |
| tenancy | 0.125 | 0.688 | 0.500 | 0.754 | 0.543 | 23.9 |

Sensitivity result: circuits stays first in all five published variants.
IPAM and virtualization trade second/third depending on the friction weight.
With equal weights dcim moves into the top three because its change pressure
dominates. That movement is the point of the exercise: inspect the concrete
bridges before committing to the order.

## Decision record 

| Candidate | Decision | Why | First safe step | Exit/rollback signal | Review date |
|---|---|---|---|---|---|
| circuits | modularize first / possible pilot only after edge review | best measured balance, but static edges mix forms/API/UI with domain use | classify its 41 outgoing and 18 incoming import edges by layer; inspect 9 data relationships | no named owner, write boundary or completion budget | — |
| virtualization | modularize first | low cohesion and many outgoing imports mean the module is not a clean seam yet | separate UI composition from domain runtime calls | extraction would require coordinated dcim/ipam changes | — |
| ipam | modularize first | high pressure plus high incoming coupling | inventory consumers before changing ownership | consumers cannot tolerate contract freezes | — |
| wireless | extract later | lower friction but also lower pressure; static edges still reach dcim heavily | classify dcim bridge edges | no operational pain case | — |
| dcim | do not extract as first service | hottest module, but also the central dependency hub | modularize internals and contracts first | extraction before reducing incoming coupling creates distributed-monolith risk | — |
| vpn | extract later | low friction but low pressure | document concrete runtime dependencies | no business case | — |
| tenancy | do not extract as first service | cohesive but broadly depended on; extracting it first moves shared dependency risk to the network | treat as shared kernel or ownership API inside the monolith | incoming data references remain broad | — |
