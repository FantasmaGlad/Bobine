#!/usr/bin/env python3
"""Vérifie la chaîne signée des trois dépôts avant toute publication locale."""
import email.utils
import gzip
import hashlib
import json
import re
import subprocess
import sys
import tarfile
import tempfile
import time
import xml.etree.ElementTree as ET
from pathlib import Path

PRIMARY = 'B77D96D72F84F36ACAA3F8729CBF497D829EE15A'
CHANNELS = ('stable', 'beta', 'canary')


def fields(text):
    return dict(re.findall(r'^([A-Za-z0-9-]+): (.*)$', text, re.M))


class Repository:
    def __init__(self, root, home):
        self.root = root
        self.home = home
        self.versions = {}
        self.bobine = {}

    def path(self, base, name):
        target = (base / name).resolve()
        if not target.is_relative_to(self.root) or not target.is_file():
            raise ValueError(f'fichier absent ou chemin interdit : {target}')
        return target

    def gpg(self, *args, output=False):
        result = subprocess.run(['gpg', '--homedir', self.home, '--batch', *args],
                                check=True, capture_output=True, text=True, timeout=60)
        return result.stdout if output else None

    def signature(self, file, suffix):
        self.gpg('--verify', str(self.path(file.parent, file.name + suffix)), str(file))


def checksum(file, expected, size=None):
    if size is not None and file.stat().st_size != int(size):
        raise ValueError(f'taille incorrecte : {file}')
    with file.open('rb') as stream:
        digest = hashlib.file_digest(stream, 'sha256').hexdigest()
    if digest != expected.lower():
        raise ValueError(f'SHA-256 incorrect : {file}')


def import_key(repo):
    key = repo.path(repo.root, 'bobine.gpg')
    listed = repo.gpg('--with-colons', '--show-keys', str(key), output=True)
    fingerprints = re.findall(r'^fpr:::::::::([A-F0-9]+):', listed, re.M)
    if not fingerprints or fingerprints[0] != PRIMARY or len(re.findall(r'^pub:', listed, re.M)) != 1:
        raise ValueError('empreinte principale inattendue ou plusieurs clés')
    repo.gpg('--import', str(key))


def authenticated_release(repo, channel, suite):
    release = repo.gpg('--decrypt', str(repo.path(suite, 'InRelease')), output=True)
    expires = fields(release).get('Valid-Until')
    if expires and email.utils.parsedate_to_datetime(expires).timestamp() < time.time():
        raise ValueError(f'Release expiré : {channel}')
    section = release.split('\nSHA256:\n', 1)[1].split('\n\n', 1)[0]
    authenticated = set()
    for digest, size, name in re.findall(r'^ ([a-f0-9]{64})\s+(\d+)\s+(\S+)$', section, re.M):
        checksum(repo.path(suite, name), digest, size)
        authenticated.add(name)
    if not authenticated:
        raise ValueError(f'aucune somme SHA-256 : {channel}')
    return authenticated


def verify_apt(repo, channel):
    suite = repo.root / 'debian/dists' / channel
    authenticated = authenticated_release(repo, channel, suite)
    for arch in ('amd64', 'arm64'):
        index = f'main/binary-{arch}/Packages'
        if index not in authenticated:
            raise ValueError(f'index APT non authentifié : {index}')
        packages = repo.path(suite, index)
        records = [fields(block) for block in packages.read_text().strip().split('\n\n')]
        if not records:
            raise ValueError(f'index APT vide : {packages}')
        repo.versions[f'apt/{channel}/{arch}'] = [record['Version'] for record in records]
        repo.bobine[f'{channel}/{arch}'] = [record['Version'] for record in records if record.get('Package') == 'bobine']
        for record in records:
            checksum(repo.path(repo.root / 'debian', record['Filename']), record['SHA256'], record['Size'])


DNF_NS = {'r': 'http://linux.duke.edu/metadata/repo', 'p': 'http://linux.duke.edu/metadata/common'}


def dnf_primary(repo, base):
    repomd = repo.path(base, 'repodata/repomd.xml')
    repo.signature(repomd, '.asc')
    primary = None
    for item in ET.parse(repomd).getroot().findall('r:data', DNF_NS):
        location = repo.path(base, item.find('r:location', DNF_NS).attrib['href'])
        digest = item.find('r:checksum', DNF_NS)
        if digest.attrib['type'] != 'sha256':
            raise ValueError('algorithme DNF non pris en charge')
        checksum(location, digest.text, item.findtext('r:size', namespaces=DNF_NS))
        if item.attrib['type'] == 'primary':
            primary = location
    if primary is None:
        raise ValueError(f'index DNF primary absent : {base}')
    return primary


def verify_dnf(repo, channel, arch):
    base = repo.root / 'fedora' / channel / arch
    with gzip.open(dnf_primary(repo, base)) as stream:
        packages = ET.parse(stream).getroot().findall('p:package', DNF_NS)
    if not packages:
        raise ValueError(f'index DNF vide : {base}')
    repo.versions[f'dnf/{channel}/{arch}'] = []
    for item in packages:
        digest = item.find('p:checksum', DNF_NS)
        if digest.attrib['type'] != 'sha256':
            raise ValueError('algorithme RPM non pris en charge')
        checksum(repo.path(base, item.find('p:location', DNF_NS).attrib['href']), digest.text,
                 item.find('p:size', DNF_NS).attrib['package'])
        version = item.find('p:version', DNF_NS).attrib
        repo.versions[f'dnf/{channel}/{arch}'].append(f"{version['ver']}-{version['rel']}")


def verify_pacman(repo, channel, arch):
    base = repo.root / 'arch' / channel / arch
    for index in ('bobine.db', 'bobine.db.tar.gz', 'bobine.files', 'bobine.files.tar.gz'):
        repo.signature(repo.path(base, index), '.sig')
    found = []
    with tarfile.open(repo.path(base, 'bobine.db')) as archive:
        for member in archive:
            if not member.name.endswith('/desc'):
                continue
            text = archive.extractfile(member).read().decode()
            values = dict(re.findall(r'%([A-Z0-9]+)%\n([^\n]+)', text))
            package = repo.path(base, values['FILENAME'])
            checksum(package, values['SHA256SUM'], values['CSIZE'])
            repo.signature(package, '.sig')
            found.append(values['VERSION'])
    if not found:
        raise ValueError(f'index Pacman vide : {base}')
    repo.versions[f'pacman/{channel}/{arch}'] = found


def write_summary(repo):
    stable = repo.bobine.get('stable/amd64', [])
    if len(set(stable)) != 1 or stable != repo.bobine.get('stable/arm64'):
        raise ValueError('versions stables APT incohérentes entre architectures')
    (repo.root / 'mirror-packages.json').write_text(json.dumps({'verified_at': int(time.time()), 'versions': repo.versions}, indent=2) + '\n')
    (repo.root / 'latest.json').write_text(json.dumps({'version': stable[0]}) + '\n')
    print(json.dumps(repo.versions, indent=2))


def verify(root):
    with tempfile.TemporaryDirectory() as home:
        repo = Repository(root.resolve(), home)
        import_key(repo)
        for channel in CHANNELS:
            verify_apt(repo, channel)
            for arch in ('x86_64', 'aarch64'):
                verify_dnf(repo, channel, arch)
                verify_pacman(repo, channel, arch)
    write_summary(repo)


if __name__ == '__main__':
    try:
        verify(Path(sys.argv[1]))
    except (ValueError, KeyError, IndexError, OSError, subprocess.CalledProcessError) as error:
        sys.exit(f'Vérification des paquets refusée : {error}')
