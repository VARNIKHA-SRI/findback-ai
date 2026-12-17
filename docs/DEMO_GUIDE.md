# Demonstration & Jury Testing Guide

## Synthetic Demo Accounts

When `DEMO_MODE_ENABLED=true` (non-production environments), run `python scripts/seed_demo.py` or click **"Initialize / Verify Demo Dataset"** on `/login`.

- **Student (Owner):** `arjun.demo@eec.edu.in`
- **Finder:** `priya.demo@eec.edu.in`
- **Rival Claimant:** `vikram.demo@eec.edu.in`
- **EEC Custodian:** `custodian.demo@eec.edu.in`
- **Transit Custodian (Cross-Campus Isolation):** `rail.custodian@findback.org`
- **Administrator:** `admin.demo@eec.edu.in`
- **Demo Password:** `FindBackDemo!2026` (overridable via `FINDBACK_DEMO_PASSWORD`)

## Full 14-Step Jury Walkthrough

1. Sign in as `arjun.demo@eec.edu.in` and open **Potential Matches** — notice two visually similar **black backpacks** ranked transparently.
2. Click **Explain Lens** on *Matte Black Wildcraft Laptop Backpack* to inspect real TF-IDF, perceptual hash, HSV colour histogram, campus zone, and temporal contributions.
3. Click **Verify Ownership** and submit private proof (`Red iron-on anime keychain`, `IEEE student membership card`).
4. Sign in as `vikram.demo@eec.edu.in`, locate the same backpack, and submit an incorrect claim (`Yellow sticker`) — **Claim Risk Guard** automatically flags `COMPETING_CLAIMS_ON_ITEM`.
5. Sign in as `custodian.demo@eec.edu.in` and open **Pending Claims → Inspect Blind Proof Vault**.
6. Compare Finder ground-truth evidence vs. both claimants, review the internal comparison score & Fraud Risk indicator, and **Approve** Arjun's claim with an audit reason.
7. Sign back in as `arjun.demo@eec.edu.in`, open **My Claims → Open Secure Pickup Pass** to view the non-PII QR code and `FB-XXXX-XXXX` manual code.
8. Sign in as `custodian.demo@eec.edu.in`, open **Secure Handover**, enter the `FB-XXXX-XXXX` code to mark the item **Returned**.
9. Attempt to submit the same `FB-XXXX-XXXX` code a second time — observe **409 Conflict** token-reuse rejection and inspect **Handover Audit** & **Analytics**.
