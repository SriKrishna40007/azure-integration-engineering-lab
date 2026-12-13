# Accepted risks for the reference Bicep (zero-budget lab, not deployed)

checkov reports 8 findings that are accepted on purpose. `scripts/validate.py` fails if any *other* finding appears or one of these changes.

| Check | Finding | Decision |
|---|---|---|
| CKV_AZURE_35 | Storage default network rule not Deny | Accepted: Consumption-plan Functions cannot reach a firewalled storage account without VNet integration (extra cost). Production: Premium plan + VNet + private endpoints |
| CKV_AZURE_206 | Storage uses LRS | Accepted: cost. Production: ZRS/GRS |
| CKV_AZURE_43 | Storage name rule | False positive: name is built from variables checkov cannot resolve (`st` + env + 10 chars, lower-case) |
| CKV_AZURE_225 | Plan not zone-redundant | Accepted: Consumption plan |
| CKV_AZURE_222 | Function public network access | Accepted: fronted by APIM in the target design; Function key still required |
| CKV_AZURE_17 | Client certificates | Not applicable: callers authenticate with subscription key + JWT |
| CKV_AZURE_212 | Minimum instance count | Accepted: Consumption plan scales to zero |
| CKV_AZURE_213 | Health check | Accepted: add a health function and `healthCheckPath` before production |

Other known weak spot: the `AzureWebJobsStorage` setting uses a storage account key (`listKeys`); production should use identity-based storage connections.
