import json, os, platform, re, shutil, subprocess, sys
from datetime import datetime, timezone
from importlib.metadata import version
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent; os.chdir(ROOT)
BICEP = shutil.which("bicep") or str(ROOT.parent / "tools" / "bicep")
ACCEPTED = {"CKV_AZURE_35", "CKV_AZURE_206", "CKV_AZURE_43", "CKV_AZURE_225", "CKV_AZURE_222", "CKV_AZURE_17", "CKV_AZURE_212", "CKV_AZURE_213"}
steps = []
def run(name, cmd):
    p = subprocess.run(cmd, capture_output=True, text=True); out = (p.stdout + p.stderr).strip()
    steps.append({"step": name, "passed": p.returncode == 0, "detail": out.splitlines()[-1][:200] if out else ""})
    print(("PASS " if p.returncode == 0 else "FAIL ") + name + " - " + steps[-1]["detail"]); return p
t = run("pytest (broker, gateway, end-to-end, functions, infra artefacts)", [sys.executable, "-m", "pytest", "-q", "tests", "-p", "no:cacheprovider"])
b = run("bicep build (no errors)", [BICEP, "build", "infra/main.bicep", "--stdout"]); b_ok = b.returncode == 0 and "Error" not in b.stderr
c = subprocess.run(["checkov", "-d", "infra", "--framework", "bicep", "--compact", "--quiet", "--skip-download"], capture_output=True, text=True)
failed = set(re.findall(r"Check: (CKV_AZURE_\d+)", c.stdout))
ok = failed == ACCEPTED
steps.append({"step": "checkov bicep: findings equal the documented accepted set", "passed": ok, "detail": f"unexpected={sorted(failed - ACCEPTED)} missing={sorted(ACCEPTED - failed)}"}); print(("PASS " if ok else "FAIL ") + steps[-1]["step"] + " - " + steps[-1]["detail"])
all_ok = t.returncode == 0 and b_ok and ok
ev = {"generated_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
 "environment": {"python": platform.python_version(), "fastapi": version("fastapi"), "azure-functions": version("azure-functions"), "pyjwt": version("pyjwt"), "checkov": version("checkov"), "bicep": subprocess.run([BICEP, "--version"], capture_output=True, text=True).stdout.strip()},
 "results": {"pytest": (re.search(r"\d+ passed", t.stdout) or [""])[0], "checkov_bicep": re.search(r"Passed checks: \d+, Failed checks: \d+", c.stdout).group(0)},
 "steps": steps, "all_passed": all_ok,
 "not_validated": ["execution on the Azure Functions host", "real Azure Service Bus / APIM behaviour", "any deployment", "Microsoft's Service Bus emulator (needs Docker)"]}
Path("evidence").mkdir(exist_ok=True); json.dump(ev, open("evidence/validation_evidence.json", "w"), indent=2)
print("\nALL PASSED" if all_ok else "\nFAILED"); sys.exit(0 if all_ok else 1)
