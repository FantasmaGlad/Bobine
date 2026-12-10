#!/usr/bin/env bash
set -euo pipefail
export LC_ALL=C
repo="${1:?copy of the Pages repository}"; message="${2:?commit message}"
remote="${PUSH_REMOTE:-origin}"; branch="${PUSH_BRANCH:-gh-pages}"
attempts="${PUSH_ATTEMPTS:-3}"; delay="${PUSH_RETRY_DELAY:-5}"
cd "$repo"
git config user.name fanta
git config user.email 193235053+FantasmaGlad@users.noreply.github.com

generated=(debian/ fedora/ arch/ bobine.gpg bobine.repo bobine-stable.repo bobine-beta.repo bobine-canary.repo latest.json mirror-packages.json)
staged=()
for path in "${generated[@]}"; do
    if [ -e "$path" ] || git ls-files --error-unmatch -- "$path" > /dev/null 2>&1; then staged+=("$path"); fi
done
[ "${#staged[@]}" -gt 0 ] || { echo "No published path in $repo." >&2; exit 1; }
git add -A -- "${staged[@]}"
if git diff --cached --quiet; then
    echo "Nothing to publish."
    exit 0
fi
git commit -q -m "$message"
if [ "${DRY_RUN:-false}" = true ]; then
    echo "Dry run: local commit only."
    git show --stat --format='%h %s' HEAD
    exit 0
fi

for attempt in $(seq 1 "$attempts"); do
    if git push "$remote" "HEAD:refs/heads/$branch"; then
        exit 0
    fi
    [ "$attempt" -lt "$attempts" ] || break
    echo "Push refused (attempt $attempt of $attempts): rebase on $remote/$branch." >&2
    git fetch "$remote" "$branch"
    if ! git rebase "$remote/$branch"; then
        git rebase --abort || true
        echo "Rebase conflict: nothing is pushed, run the publication again." >&2
        exit 1
    fi
    sleep $((delay * attempt))
done
echo "Push failed after $attempts attempts." >&2
exit 1
