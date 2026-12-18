# Security Policy

[Version française](fr/SECURITY.md). Disclosure site: [security.bobine.fit](https://security.bobine.fit). Signed [security.txt](https://bobine.fit/.well-known/security.txt) ([RFC 9116](https://www.rfc-editor.org/rfc/rfc9116)). OpenSSF Best Practices: [passing](https://www.bestpractices.dev/projects/18322).

## Supported versions

Fixes land in the latest Stable release and `canary` (`main`). `beta` receives fixes in its next curated batch. Earlier releases receive no backports.

## Reporting

Never open a public issue or pull request for a vulnerability. Report privately through [GitHub Security Advisories](https://github.com/FantasmaGlad/Bobine/security/advisories/new) (preferred) or encrypted email to [security@bobine.fit](mailto:security@bobine.fit). Include affected component, version, reproduction steps, impact and a minimal proof of concept. Attach your public key for an encrypted reply.

| Field | Value |
| :--- | :--- |
| Identity | Bobine Security `<security@bobine.fit>` |
| Algorithms | Ed25519 (sign), Curve25519 (encrypt) |
| Fingerprint | `23CA D324 C507 FB0F 97E6 AECA 6E4C 020E F8BD FEB2` |
| Validity | 2026-10-07 to 2028-10-06 |

Verify the fingerprint across at least two independent channels: [repository key](security/bobine-security-public-key.asc), [bobine.fit](https://bobine.fit/.well-known/security.asc), [security.bobine.fit](https://security.bobine.fit/security.asc), DNS (`openpgp4fpr`, `OPENPGPKEY`), or WKD:

```bash
gpg --locate-keys security@bobine.fit
gpg --fingerprint security@bobine.fit
```

## Timelines

Targets, not contractual commitments:

| Step | Target |
| :--- | :--- |
| Acknowledgment | within 7 days |
| Assessment | after acknowledgment |
| Fix | next release, CVE when warranted |
| Disclosure | 90 days default (adjustable) |

## Scope

**In scope**: Bobine application and installers, `bobine.fit`, `packages.bobine.fit`, `security.bobine.fit`, the Homebrew tap and the signing chain.

**Trust model**: local network only, no user accounts. Public peer and forwarded IPs (`X-Forwarded-For`, `Forwarded`) are rejected unless allowed via `BOBINE_ALLOWED_NETWORKS`. Proxied requests never receive local-screen rights; cross-origin state-changing requests and WebSockets are rejected; installers restrict firewall rules to private networks. Bypassing any of these controls is in scope.

**Out of scope**: third-party services (Cloudflare, GitHub), social engineering, physical access, DoS, mass scans, findings without demonstrable impact, content or translation errors.

**Good-faith research**: no legal action for good-faith testing within scope; do not destroy data, disrupt service, install persistence or disclose before fix. No bounty program.

## Verification

Package and `SHA256SUMS` signing key ([`bobine.gpg`](https://packages.bobine.fit/bobine.gpg)):

| Key | Fingerprint |
| :--- | :--- |
| Primary | `B77D 96D7 2F84 F36A CAA3 F872 9CBF 497D 829E E15A` |
| Signing subkey | `941B 6F52 6A72 59F4 694C F4BC 1B5D 18A9 76FA AD15` |

Release artifacts since 2026-11-18 carry Sigstore provenance attestations:

```bash
gh attestation verify <file> --repo FantasmaGlad/Bobine
```

## Key history

| Date | Change |
| :--- | :--- |
| 2026-10-07 | Report key `23CA...FEB2` published; `security.txt` signed. |
| 2026-10-08 | `security.bobine.fit` and DNS `openpgp4fpr` published. |
| 2026-11-18 | Sigstore provenance attestations added to releases. |
