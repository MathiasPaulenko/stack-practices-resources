#Requires -Modules Microsoft.Graph.Authentication, Microsoft.Graph.DeviceManagement
# Endpoint compliance overview for Intune-managed devices. Read-only.
#
# Validated against the Microsoft Graph v1.0 managedDevice reference
# (learn.microsoft.com/graph/api/resources/intune-devices-manageddevice):
#   - the encryption property is `isEncrypted` (Boolean), NOT `encryptionState`
#   - complianceState supports the $filter operators `eq` and `or` server-side,
#     so non-compliant filtering is done client-side with Where-Object
# NOT executed against a real tenant — syntax-checked with the PowerShell
# parser (see evidence/intune-powershell-parse.txt). Run in a test tenant first.

Connect-MgGraph -Scopes 'DeviceManagementManagedDevices.Read.All' -NoWelcome

# Compliance + encryption overview across enrolled devices.
# -Property matters: without it the cmdlet does not select isEncrypted.
Get-MgDeviceManagementManagedDevice -All -Property 'deviceName','operatingSystem','osVersion','complianceState','isEncrypted','lastSyncDateTime' |
  Select-Object DeviceName, OperatingSystem, OsVersion, ComplianceState, IsEncrypted, LastSyncDateTime |
  Format-Table -AutoSize

# Devices reporting unencrypted storage — the checklist's first control.
Get-MgDeviceManagementManagedDevice -All -Property 'deviceName','operatingSystem','isEncrypted','complianceState' |
  Where-Object { -not $_.IsEncrypted } |
  Select-Object DeviceName, OperatingSystem, IsEncrypted, ComplianceState

# Non-compliant devices, filtered client-side because `ne` is not a supported
# server-side operator for complianceState.
Get-MgDeviceManagementManagedDevice -All -Property 'deviceName','userPrincipalName','complianceState' |
  Where-Object { $_.ComplianceState -ne 'compliant' } |
  Select-Object DeviceName, UserPrincipalName, ComplianceState
