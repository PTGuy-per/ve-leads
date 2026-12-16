"""Create (or reset) the QA test accounts. QA ONLY: refuses to touch the live database.

Run from the project folder:  python3 loader/tools/qa_accounts.py

Uses the keys in .env.qa. Creates, in the QA project:
  qa-staff@ve-leads.test     owner (sees everything)
  qa-customer@ve-leads.test  customer of "QA Customer Co": Regional plan, active, Texas + California
  qa-ended@ve-leads.test     customer of "QA Ended Co": plan cancelled and ended, Texas
  qa-research@ve-leads.test  researcher (Research page and contact page only)
Each gets a random password, saved in .env.qa (QA_PASSWORD_STAFF, ..._CUSTOMER, ..._ENDED, ..._RESEARCH).
Running it again keeps existing passwords (add --new-passwords to reset them) and resets the
test companies; nothing else is touched.
See deploy/QA.md.
"""
import json
import secrets
import sys
import urllib.error
import urllib.request
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ENV_QA = ROOT / ".env.qa"
LIVE_REF = "qnfggixssqzrfhjjfqyv"

CO_ACTIVE = "00000000-0000-4000-a000-00000000c001"
CO_ENDED = "00000000-0000-4000-a000-00000000c002"
ACCOUNTS = [
    ("STAFF", "qa-staff@ve-leads.test"),
    ("CUSTOMER", "qa-customer@ve-leads.test"),
    ("ENDED", "qa-ended@ve-leads.test"),
    ("RESEARCH", "qa-research@ve-leads.test"),
]


def read_env():
    if not ENV_QA.exists():
        sys.exit("No .env.qa in the project folder. See deploy/QA.md.")
    vals = {}
    for line in ENV_QA.read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            vals[k.strip()] = v.strip().strip('"').strip("'")
    return vals


def write_passwords(passwords):
    lines = [l for l in ENV_QA.read_text().splitlines() if not l.startswith("QA_PASSWORD_")]
    lines += [f"QA_PASSWORD_{k}={v}" for k, v in passwords.items()]
    ENV_QA.write_text("\n".join(lines) + "\n")


def call(env, method, path, body=None, prefer=None):
    headers = {"apikey": env["SUPABASE_SECRET_KEY"], "Authorization": "Bearer " + env["SUPABASE_SECRET_KEY"],
               "Content-Type": "application/json"}
    if prefer:
        headers["Prefer"] = prefer
    req = urllib.request.Request(env["SUPABASE_URL"].rstrip("/") + path, method=method, headers=headers,
                                 data=json.dumps(body).encode() if body is not None else None)
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            raw = r.read()
            return json.loads(raw) if raw else None
    except urllib.error.HTTPError as e:
        sys.exit(f"{method} {path.split('?')[0]} failed ({e.code}): {e.read().decode(errors='replace')[:300]}")


def main():
    env = read_env()
    url = env.get("SUPABASE_URL", "")
    if not url or not env.get("SUPABASE_SECRET_KEY"):
        sys.exit(".env.qa needs SUPABASE_URL and SUPABASE_SECRET_KEY.")
    if LIVE_REF in url:
        sys.exit("STOP: .env.qa points at the LIVE database. Test accounts are for QA only.")

    today = date.today()
    # Test companies
    call(env, "POST", "/rest/v1/companies?on_conflict=id", [
        {"id": CO_ACTIVE, "name": "QA Customer Co", "plan": "regional", "status": "active", "billing": "monthly",
         "states": ["TX", "CA"], "all_states": False, "price_version": 1,
         "renews": str(today + timedelta(days=365)), "note": "QA test company"},
        {"id": CO_ENDED, "name": "QA Ended Co", "plan": "starter", "status": "cancelled", "billing": "monthly",
         "states": ["TX"], "all_states": False, "price_version": 1,
         "renews": str(today - timedelta(days=10)), "note": "QA test company (plan ended)"},
    ], prefer="resolution=merge-duplicates,return=minimal")
    call(env, "POST", "/rest/v1/company_users?on_conflict=email", [
        {"email": "qa-customer@ve-leads.test", "company_id": CO_ACTIVE, "added_by": "qa setup"},
        {"email": "qa-ended@ve-leads.test", "company_id": CO_ENDED, "added_by": "qa setup"},
    ], prefer="resolution=merge-duplicates,return=minimal")
    call(env, "POST", "/rest/v1/staff_roles?on_conflict=email", [
        {"email": "qa-staff@ve-leads.test", "role": "owner", "added_by": "qa setup"},
        {"email": "qa-research@ve-leads.test", "role": "researcher", "added_by": "qa setup"},
    ], prefer="resolution=merge-duplicates,return=minimal")

    # Sign-in accounts with passwords (QA only)
    existing = {u["email"]: u["id"] for u in (call(env, "GET", "/auth/v1/admin/users?per_page=1000") or {}).get("users", [])}
    passwords = {}
    fresh = "--new-passwords" in sys.argv
    for key, email in ACCOUNTS:
        old = env.get(f"QA_PASSWORD_{key}")
        if email in existing and old and not fresh:   # keep the password already in .env.qa
            passwords[key] = old
            continue
        pw = secrets.token_urlsafe(18)
        passwords[key] = pw
        if email in existing:
            call(env, "PUT", f"/auth/v1/admin/users/{existing[email]}", {"password": pw, "email_confirm": True})
        else:
            call(env, "POST", "/auth/v1/admin/users", {"email": email, "password": pw, "email_confirm": True})
    write_passwords(passwords)
    print("QA test accounts ready (passwords saved in .env.qa):")
    for key, email in ACCOUNTS:
        print(f"  {email}")


if __name__ == "__main__":
    main()
