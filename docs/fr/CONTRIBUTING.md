# Contribuer à Bobine

Bobine fonctionne sans surveillance dans des salles de sport et des studios : une régression arrête un cours. Les tickets et demandes de fusion peuvent être rédigés en français ou en anglais. [English version](../CONTRIBUTING.md). La participation suit [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md). Les failles suivent [SECURITY.md](SECURITY.md).

## Périmètre et discipline

Ouvrir un ticket d'abord pour tout changement non trivial (fonctionnalité, changement de comportement, refactorisation, nouvelle dépendance). Une seule modification logique par demande de fusion ; ne pas mêler correction et refactorisation.

Respecter l'architecture mono-processus et hors ligne (FastAPI et SQLite) ; aucun service cloud ni démon supplémentaire sans accord préalable.

Corriger la cause racine, pas le symptôme : aucun `try`/`except` silencieux, nouvelle tentative, attente ni contournement masquant une erreur.

Vous répondez de chaque ligne soumise : la comprendre, l'exécuter, vérifier que sa licence permet une distribution sous MIT, sans envoi automatisé ou non relu.

Profils cibles : Android et Android TV (ARM), Linux bureau, Windows et macOS ; indiquer exactement ce qui a été testé et ce qui ne l'a pas été.

Tout changement de schéma passe par une migration idempotente dans `backend/app/database/` couverte par un test sur base existante. Toute correction de bug inclut un test qui échoue sans elle ; tout nouveau comportement teste le cas nominal et les échecs.

## Vérifications

Exécuter les contrôles de chaque composant touché avant d'ouvrir une demande de fusion. La CI applique les mêmes ; une demande de fusion n'est fusionnée que si le contrôle requis `ci-ok` passe.

Backend (Python 3.11-3.13, nécessite `ffmpeg`, `pytest`, `httpx`) :

```bash
ruff check .
python -m compileall -q backend/app scripts
PYTHONPATH=backend python -m pytest backend/tests -q
```

Frontend (Node 22, dans `frontend/`) :

```bash
npm ci && npm test && npx tsc --noEmit && npm run lint && npm run build
```

Rust (dans `native/`, pour tout l'espace de travail) :

```bash
cargo clippy --locked --all-targets -- -D warnings
cargo test --locked
```

Formatage de tout l'espace de travail (dans `native/`) et licences des dépendances média embarquées (à la racine du dépôt) :

```bash
cargo fmt --all --check
python3 scripts/ci/check-media-licenses.py --offline
```

## Commits et demandes de fusion

Les commits suivent [Conventional Commits](https://www.conventionalcommits.org/) en anglais, en minuscules : `type(scope): imperative subject`, le scope étant facultatif.

| Type | Usage |
| :--- | :--- |
| `feat` | fonctionnalité visible |
| `fix` | correction de bug |
| `refactor` | changement sans effet externe |
| `perf` | gain de performance mesuré |
| `test` | tests uniquement |
| `docs` | documentation uniquement |
| `build`, `ci`, `chore` | empaquetage, CI, maintenance |
| `revert` | annulation d'un commit |

Fusionner `main` dans sa branche quand elle prend du retard, ne jamais rebaser une branche poussée, garder chaque commit compilable et retirer les commits fixup ou wip. Ne jamais commiter de secrets, données personnelles, médias, hôtes réels ou artefacts générés. Ne pas modifier `VERSION` ni `docs/releases/`.

Indiquer dans la demande de fusion : problème et cause, approche, commandes et plateformes testées, risques et mise à jour de documentation.

## Dépendances et licence

Toute nouvelle dépendance exige une justification dans la demande de fusion : besoin, alternatives, licence compatible avec une distribution sous MIT, maintenance, fonctionnement hors ligne et empreinte.

Les contributions sont acceptées sous [licence MIT](../../LICENSE).
