import json, re, subprocess, xml.etree.ElementTree as ET
from pathlib import Path

def test_apim_policy_is_well_formed_and_has_required_controls():
    root = ET.parse("infra/apim-policy.xml").getroot()
    inbound = [e.tag for e in root.find("inbound")]
    for control in ("check-header", "validate-jwt", "rate-limit-by-key", "set-header"):
        assert control in inbound, control
    assert root.find("inbound/validate-jwt/required-claims/claim/value").text == "orders.write"

def test_bicep_enforces_security_properties():
    t = Path("infra/main.bicep").read_text()
    for needle in ("disableLocalAuth: true", "minimumTlsVersion: 'TLS1_2'", "allowBlobPublicAccess: false", "httpsOnly: true",
                   "maxDeliveryCount: 5", "deadLetteringOnMessageExpiration: true", "requiresDuplicateDetection: true", "ftpsState: 'Disabled'"):
        assert needle in t, needle
    assert "listKeys" in t        # known weak spot recorded in docs: storage key for AzureWebJobsStorage

def test_gateway_policies_match_apim_policy_controls():
    gw = Path("src/integration/gateway.py").read_text()
    for marker in ("Ocp-Apim-Subscription-Key".lower().replace("-", "_"), "jwt.decode", "check_rate", "x_correlation_id"):
        assert marker in gw, marker
