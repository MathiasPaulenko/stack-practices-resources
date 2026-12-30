# Validation notes — measured 2026-12-29, reviewed 2026-12-30

## Deterministic edge sample

`validation-sample.csv` contains a deterministic every-Nth sample of 20
cross-module import edges and 10 cross-module data edges. The sample covers
the whole measured module graph, including platform modules; it is not
limited to candidate-to-candidate pairs. The sample was reviewed manually
against NetBox commit `f0c1444a0e4d820a9e6805bbb766aed3d6fcda20`.

Result:

- **20/20 import rows** matched the recorded source file, line and target
  module.
- **10/10 data rows** matched the recorded source file, line and target
  `app.Model`.

This is a syntactic precision check: the extractor found real statements
where it said it found them. It is not a claim that every counted edge has
the same architectural cost.

The 2026-12-30 review reran the analysis after tightening the test-file
exclusion to cover `tests.py` and `test_*.py` as well as `tests/`
directories. That removed one platform-module test edge and changed the
sample ordering. The measured production total is now **582 import edges**.

## Example reading of the sample

The sample deliberately includes edges of different architectural weight:

- `netbox/circuits/graphql/filters.py:10` imports
  `dcim.graphql.filter_mixins`. This is GraphQL filter composition.
- `netbox/dcim/filtersets.py:10` imports `circuits.models`. The target is a
  model surface even though the importing file belongs to the filter layer.
- `netbox/extras/api/serializers_/configcontexts.py:4` imports
  `dcim.api.serializers_.devicetypes`. This is API-layer composition.
- `netbox/ipam/views.py:31` imports `virtualization.forms`. This is view
  and form composition, not automatically data ownership.
- `netbox/wireless/forms/bulk_import.py:6` imports `ipam.models`. This is
  bulk-import validation reaching into another domain.

That variety is why the guide presents the ranking as a screening aid, not
as an automated migration plan.

## Data-edge examples checked

The data sample includes:

- `circuits.models.Circuit.tenant -> tenancy.Tenant`
- `circuits.models.VirtualCircuit.interface -> dcim.Interface` (one-to-one)
- `dcim.models.Interface.wireless_lans -> wireless.WirelessLAN` (many-to-many)
- `dcim.models.Device.cluster -> virtualization.Cluster`
- `virtualization.models.VirtualMachine.device -> dcim.Device`
- `vpn.models.L2VPN.export_targets -> ipam.RouteTarget` (many-to-many)

These examples are useful in the guide because they show two different
dependency directions: modules that own data others need, and modules whose
own objects are extensions or overlays of shared physical/IP inventory.

## Known precision limits

- A `from x import *` statement counts once even if it makes several names
  available. Example: `netbox/dcim/models/device_components.py:33` imports
  `wireless.choices` with a star import.
- The extractor treats a typed import the same as a hot-path import.
- Target-layer classification is mechanical. `dcim.models` can be imported
  for a runtime domain rule, a serializer, a form or a type reference; the
  layer alone does not establish criticality.
- Model inheritance, mixin reuse, generic relations and queries that join by
  convention are outside the measured edge set.
- Incoming and outgoing counts measure dependency direction. They do not
  infer organizational ownership or runtime criticality.

## Reproduce the check

```bash
python analysis/analyze_netbox_seams.py --repo .cache/netbox --out results
```

Then compare any row in `results/validation-sample.csv` with the pinned
NetBox source. The row's `file` path is relative to the repository root.
