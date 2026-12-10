#!/usr/bin/env bash
set -euo pipefail
export LC_ALL=C
family="${1:?deb, rpm or arch}"; channel="${2:?channel (stable, beta, canary...)}"
packages=$(realpath "${3:?signed packages}"); destination=$(realpath "${4:?copy of the Pages repository}")
case "$family" in deb|rpm|arch) ;; *) exit 2 ;; esac
. "$(dirname "$0")/container-images.sh"
python3 "$(dirname "$0")/../../packaging/common/channel.py" is-channel "$channel" || exit 2
[ "$destination" != / ] && [ "$destination" != "$packages" ] || exit 2
fingerprint="${BOBINE_SIGNING_FINGERPRINT:-B77D96D72F84F36ACAA3F8729CBF497D829EE15A}"
[[ "$fingerprint" =~ ^[A-F0-9]{40}$ ]] || exit 2
gpg --batch --armor --export "$fingerprint" > "$destination/bobine.gpg"
test -s "$destination/bobine.gpg"

if [ "$family" = deb ]; then
    debian_dir="$destination/debian"
    [ ! -L "$debian_dir" ] || exit 2
    mkdir -p "$debian_dir/conf"
    if [ ! -f "$debian_dir/conf/distributions" ]; then
        cat > "$debian_dir/conf/distributions" <<EOF
Origin: Bobine
Label: Bobine Official Repository
Codename: stable
Architectures: amd64 arm64
Components: main
Description: Official APT repository of Bobine (Stable channel)
SignWith: ${fingerprint: -16}
ValidFor: 365d

Origin: Bobine
Label: Bobine Official Repository (Beta)
Codename: beta
Architectures: amd64 arm64
Components: main
Description: Official APT repository of Bobine (Beta channel)
SignWith: ${fingerprint: -16}
ValidFor: 365d

Origin: Bobine
Label: Bobine Official Repository (Canary)
Codename: canary
Architectures: amd64 arm64
Components: main
Description: Official APT repository of Bobine (Canary channel)
SignWith: ${fingerprint: -16}
ValidFor: 30d
EOF
    elif ! grep -q "arm64" "$debian_dir/conf/distributions"; then
        sed -i 's/^Architectures: amd64$/Architectures: amd64 arm64/' "$debian_dir/conf/distributions"
    fi
    python3 "$(dirname "$0")/apt-validity.py" apply "$debian_dir/conf/distributions"
    mapfile -d '' deb_amd64_matches < <(find "$packages" -type f -name "bobine_*_amd64.deb" -print0)
    mapfile -d '' deb_arm64_matches < <(find "$packages" -type f -name "bobine_*_arm64.deb" -print0)
    [ "${#deb_amd64_matches[@]}" = 1 ] && [ "${#deb_arm64_matches[@]}" = 1 ] || { echo "Two deb packages (amd64 and arm64) expected." >&2; exit 1; }
    deb_amd64="${deb_amd64_matches[0]}"
    deb_arm64="${deb_arm64_matches[0]}"
    if [ "$channel" = beta ] || [ "$channel" = canary ]; then
        reprepro -b "$debian_dir" remove "$channel" bobine || true
        reprepro -b "$debian_dir" includedeb "$channel" "$deb_amd64"
        reprepro -b "$debian_dir" includedeb "$channel" "$deb_arm64"
    else
        deb_version="$(dpkg-deb -f "$deb_amd64" Version)"
        if reprepro -b "$debian_dir" list stable bobine | grep -q " ${deb_version}\$"; then
            reprepro -b "$debian_dir" remove stable bobine
        fi
        reprepro -b "$debian_dir" includedeb stable "$deb_amd64"
        reprepro -b "$debian_dir" includedeb stable "$deb_arm64"
    fi
    suites=$(sed -n 's/^Codename: //p' "$debian_dir/conf/distributions")
    for suite in $suites; do
        reprepro -b "$debian_dir" list "$suite" | awk '$2 != "bobine" {print $2}' | sort -u \
            | xargs -r reprepro -b "$debian_dir" remove "$suite"
    done
    cat "$debian_dir"/dists/*/main/binary-*/Packages | sed -n 's/^Filename: //p' | sort -u > "$debian_dir/.referenced.txt"
    if [ -s "$debian_dir/.referenced.txt" ]; then
        (
            cd "$debian_dir"
            find pool -type f | sort > .pool-files.txt
            comm -23 .pool-files.txt .referenced.txt | xargs -r -d '\n' rm -f --
            find pool -type d -empty -delete
        )
    fi
    rm -f "$debian_dir/.referenced.txt" "$debian_dir/.pool-files.txt"
    for suite in $suites; do
        [ ! -f "$debian_dir/dists/$suite/InRelease" ] || gpg --batch --verify "$debian_dir/dists/$suite/InRelease"
    done
    exit 0
fi

index_rpm_repository() {
    createrepo_c --general-compress-type=gz "$1"
    gpg --batch --yes --local-user "$fingerprint" --armor --detach-sign "$1/repodata/repomd.xml"
    gpg --batch --verify "$1/repodata/repomd.xml.asc" "$1/repodata/repomd.xml"
}

for arch in x86_64 aarch64; do
    if [ "$family" = rpm ]; then
        sub_dir="fedora"
        suffix=".$arch.rpm"
    else
        sub_dir="arch"
        suffix="-$arch.pkg.tar.zst"
    fi
    target="$destination/$sub_dir/$channel/$arch"
    [ ! -L "$destination/$sub_dir" ] && [ ! -L "$destination/$sub_dir/$channel" ] && [ ! -L "$target" ] || exit 2
    mapfile -d '' matches < <(find "$packages" -type f -name "bobine-*$suffix" -print0)
    [ "${#matches[@]}" = 1 ] || { echo "One $family/$arch package expected." >&2; exit 1; }
    package="${matches[0]}"
    if [ "$family" = rpm ]; then
        verification=$(rpmkeys --dbpath "${BOBINE_RPMDB:?rpm verification database}" --checksig "$package")
        echo "$verification"
        [[ "$verification" == *"digests signatures OK"* ]] || exit 1
    else
        gpg --batch --verify "$package.sig" "$package"
    fi
    rm -rf "$target"
    mkdir -p "$target"
    cp "$package" "$target/"
    if [ "$family" = rpm ]; then
        index_rpm_repository "$target"
        for other in "$destination/$sub_dir"/*/"$arch"; do
            [ -d "$other" ] && [ "$other" != "$target" ] || continue
            foreign=()
            for rpm_file in "$other"/*.rpm; do
                [ -f "$rpm_file" ] || continue
                [ "$(rpm -qp --queryformat '%{NAME}' "$rpm_file" 2>/dev/null)" = bobine ] || foreign+=("$rpm_file")
            done
            [ "${#foreign[@]}" -gt 0 ] || continue
            rm -f -- "${foreign[@]}"
            index_rpm_repository "$other"
        done
    else
        cp "$package.sig" "$target/"
        "${CONTAINER_ENGINE:-docker}" run --rm --network=none -v "$target:/repo" "$ARCH_IMAGE" \
            bash -ec 'repo-add /repo/bobine.db.tar.gz /repo/*.pkg.tar.zst'
        for name in bobine.db bobine.files; do
            gpg --batch --yes --local-user "$fingerprint" --detach-sign "$target/$name.tar.gz"
            gpg --batch --verify "$target/$name.tar.gz.sig" "$target/$name.tar.gz"
            cp --remove-destination "$target/$name.tar.gz" "$target/$name"
            cp "$target/$name.tar.gz.sig" "$target/$name.sig"
        done
    fi
done
if [ "$family" = rpm ]; then
    mkdir -p "$destination/fedora"
    for suite in stable beta canary; do
        cat > "$destination/fedora/bobine-$suite.repo" <<EOF
[bobine-$suite]
name=Bobine ($suite)
baseurl=https://packages.bobine.fit/fedora/$suite/\$basearch/
enabled=1
gpgcheck=1
repo_gpgcheck=1
gpgkey=https://packages.bobine.fit/bobine.gpg
EOF
        cp "$destination/fedora/bobine-$suite.repo" "$destination/bobine-$suite.repo"
    done
    cp "$destination/fedora/bobine-stable.repo" "$destination/fedora/bobine.repo"
    cp "$destination/fedora/bobine-stable.repo" "$destination/bobine.repo"
fi
