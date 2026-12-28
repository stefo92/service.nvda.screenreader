"""Checks the add-on and creates the packages in dist/ (standard library only).

  python tools/build.py          check and build
  python tools/build.py --check  only check
"""
import ast
import os
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ADDON_ID = 'service.nvda.screenreader'
REQUIRED = (
    'addon.xml', 'service.py', 'LICENSE.txt', 'resources/settings.xml', 'resources/lib/main.py',
    'resources/bin/x64/nvdaControllerClient.dll', 'resources/bin/LICENSE-nvdaControllerClient.txt',
    'resources/language/resource.language.en_gb/strings.po', 'resources/language/resource.language.it_it/strings.po',
)
INSTALLER = ('Installa.cmd', 'Disinstalla.cmd', 'Install.ps1')
SKIP_DIRS = {'__pycache__'}
SKIP_FILES = re.compile(r'^\.|^(thumbs\.db|desktop\.ini)$|~$|\.(pyc|pyo|tmp|bak|orig|swp|log)$', re.I)
STAMP = (2020, 1, 1, 0, 0, 0)  # the same input always gives the same packages


class BuildError(Exception):
    pass


def files(folder):
    """Files to ship under folder, as sorted relative paths with forward slashes."""
    found = []
    for path, dirs, names in os.walk(folder):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS and not d.startswith('.')]
        found += [os.path.relpath(os.path.join(path, n), folder).replace(os.sep, '/') for n in names if not SKIP_FILES.search(n)]
    return sorted(found)


def check(root=ROOT):
    """Raises BuildError listing every problem; returns the version of the add-on."""
    addon = os.path.join(root, ADDON_ID)
    names = files(addon)
    problems = ['missing: ' + name for name in REQUIRED if name not in names]
    problems += ['missing: installer/' + n for n in INSTALLER if not os.path.isfile(os.path.join(root, 'installer', n))]
    version = None
    for name in names:
        path = os.path.join(addon, *name.split('/'))
        try:
            if name.endswith('.xml'):
                tree = ET.parse(path).getroot()
                if name == 'addon.xml':
                    version = tree.get('version', '')
                    if tree.tag != 'addon' or tree.get('id') != ADDON_ID:
                        problems.append('addon.xml: the id must be ' + ADDON_ID)
                    if not re.match(r'\d+\.\d+\.\d+([~+][\w.]+)?$', version):
                        problems.append('addon.xml: invalid version %r' % version)
                    if not tree.get('name') or not tree.get('provider-name'):
                        problems.append('addon.xml: name or provider-name is missing')
                    services = [e.get('library') for e in tree.findall('extension') if e.get('point') == 'xbmc.service']
                    if services != ['service.py']:
                        problems.append('addon.xml: one xbmc.service extension with service.py is required')
            elif name.endswith('.py'):
                with open(path, 'rb') as f:
                    ast.parse(f.read(), name, feature_version=(3, 8))
        except (ET.ParseError, SyntaxError, ValueError) as e:
            problems.append('%s: %s' % (name, e))
    strings = os.path.join(root, 'tools', 'make_strings.py')
    if os.path.isfile(strings):
        done = subprocess.run([sys.executable, strings, '--check'], cwd=root, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        if done.returncode:
            problems.append('make_strings.py --check: ' + done.stdout.decode('utf-8', 'replace').strip())
    if problems:
        raise BuildError('\n'.join(problems))
    return version


def write_zip(target, entries):
    """entries: (name in the archive, source path). The archive appears only when complete."""
    partial = target + '.tmp'
    try:
        with zipfile.ZipFile(partial, 'w', zipfile.ZIP_DEFLATED) as archive:
            for name, source in sorted(entries):
                info = zipfile.ZipInfo(name, STAMP)
                info.compress_type = zipfile.ZIP_DEFLATED
                info.create_system = 0
                with open(source, 'rb') as f:
                    archive.writestr(info, f.read())
        os.replace(partial, target)
    finally:
        if os.path.exists(partial):
            os.remove(partial)


def build(root=ROOT):
    """Checks, then writes both packages; returns their paths."""
    version = check(root)
    addon = [('%s/%s' % (ADDON_ID, n), os.path.join(root, ADDON_ID, *n.split('/'))) for n in files(os.path.join(root, ADDON_ID))]
    extra = [(n, os.path.join(root, 'installer', n)) for n in INSTALLER]
    docs = os.path.join(root, 'docs')
    if os.path.isdir(docs):
        extra += [('docs/' + n, os.path.join(docs, n)) for n in files(docs)
                  if '/' not in n and n.lower().endswith('.md') and n != 'ARCHITECTURE.md']
    dist = os.path.join(root, 'dist')
    os.makedirs(dist, exist_ok=True)
    packages = [os.path.join(dist, '%s-%s.zip' % (ADDON_ID, version)), os.path.join(dist, 'NVDA-Kodi-%s-installer.zip' % version)]
    write_zip(packages[0], addon)
    write_zip(packages[1], addon + extra)
    return packages


if __name__ == '__main__':
    try:
        if '--check' in sys.argv[1:]:
            print('OK, version ' + check())
        else:
            print('\n'.join(build()))
    except BuildError as error:
        sys.exit(str(error))
