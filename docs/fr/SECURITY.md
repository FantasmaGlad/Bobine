# Politique de sécurité

[English version](../SECURITY.md). Site dédié : [security.bobine.fit](https://security.bobine.fit/fr/). [`security.txt`](https://bobine.fit/.well-known/security.txt) signé ([RFC 9116](https://www.rfc-editor.org/rfc/rfc9116)). OpenSSF Best Practices : [niveau passing](https://www.bestpractices.dev/fr/projects/18322).

## Versions prises en charge

Les correctifs paraissent dans la dernière Stable et dans `canary` (`main`). `beta` les reçoit au lot suivant. Les versions antérieures ne reçoivent aucun rétroportage.

## Signalement

Ne jamais ouvrir de ticket ou de demande de fusion publics pour une vulnérabilité. Signaler en privé via [GitHub Security Advisories](https://github.com/FantasmaGlad/Bobine/security/advisories/new) (privilégié) ou par courriel chiffré à [security@bobine.fit](mailto:security@bobine.fit). Indiquer composant, version, étapes de reproduction, impact et preuve de concept minimale. Joindre votre clé publique pour une réponse chiffrée.

| Champ | Valeur |
| :--- | :--- |
| Identité | Bobine Security `<security@bobine.fit>` |
| Algorithmes | Ed25519 (signature), Curve25519 (chiffrement) |
| Empreinte | `23CA D324 C507 FB0F 97E6 AECA 6E4C 020E F8BD FEB2` |
| Validité | 2026-10-07 au 2028-10-06 |

Vérifier l'empreinte sur au moins deux canaux indépendants : [clé du dépôt](../security/bobine-security-public-key.asc), [bobine.fit](https://bobine.fit/.well-known/security.asc), [security.bobine.fit](https://security.bobine.fit/security.asc), DNS (`openpgp4fpr`, `OPENPGPKEY`) ou WKD :

```bash
gpg --locate-keys security@bobine.fit
gpg --fingerprint security@bobine.fit
```

## Délais

Objectifs, sans engagement contractuel :

| Étape | Objectif |
| :--- | :--- |
| Accusé de réception | sous 7 jours |
| Évaluation | après accusé de réception |
| Correctif | prochaine release, CVE si justifié |
| Divulgation | 90 jours par défaut (ajustable) |

## Périmètre

**Dans le périmètre** : application Bobine et installateurs, `bobine.fit`, `packages.bobine.fit`, `security.bobine.fit`, tap Homebrew et chaîne de signature.

**Modèle de confiance** : réseau local seul, sans compte. Toute IP publique (pair TCP, `X-Forwarded-For`, `Forwarded`) est refusée sauf autorisation par `BOBINE_ALLOWED_NETWORKS`. Une requête relayée n'a jamais les droits de l'écran local ; les requêtes modifiantes et WebSockets d'une autre origine sont refusés ; les installateurs limitent le pare-feu aux réseaux privés. Contourner ces contrôles est dans le périmètre.

**Hors périmètre** : services tiers (Cloudflare, GitHub), ingénierie sociale, accès physique, déni de service, scans massifs, constats sans impact démontrable, erreurs de contenu ou traduction.

**Recherche de bonne foi** : aucune poursuite dans le périmètre ci-dessus ; ne pas détruire de données, perturber le service, installer de persistance ni divulguer avant correctif. Pas de programme de prime.

## Vérification

Clé de signature des paquets et de `SHA256SUMS` ([`bobine.gpg`](https://packages.bobine.fit/bobine.gpg)) :

| Clé | Empreinte |
| :--- | :--- |
| Clé principale | `B77D 96D7 2F84 F36A CAA3 F872 9CBF 497D 829E E15A` |
| Sous-clé de signature | `941B 6F52 6A72 59F4 694C F4BC 1B5D 18A9 76FA AD15` |

Les artefacts publiés depuis le 2026-11-18 portent une attestation de provenance Sigstore :

```bash
gh attestation verify <fichier> --repo FantasmaGlad/Bobine
```

## Historique des clés

| Date | Modification |
| :--- | :--- |
| 2026-10-07 | Publication de la clé `23CA...FEB2` et signature de `security.txt`. |
| 2026-10-08 | Publication de `security.bobine.fit` et de l'entrée DNS `openpgp4fpr`. |
| 2026-11-18 | Ajout des attestations de provenance Sigstore aux releases. |
