"""Prepare local release trees from the two TLC-G2 QA commits."""
import os
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

WORKSPACE = Path('/home/lalo/Workspace')
COMMON_OMISSIONS = ('AGENTS.md', 'tools/review-pr.sh')
RELEASES = (
    (
        'Backend',
        'tlc-g2-backend-core-backend',
        '70e00147c5a0c7d72fc45d7534dc5aea1e798277',
        ('tools/migracion-legado/MEMORIA_TECNICA_migracion.md', 'tools/migracion-legado/RUNBOOK.md'),
    ),
    (
        'Frontend',
        'tlc-g2-frontend-web-frontend',
        '6b0ece1cbcb42f6efec13382499c6cbfdd391816',
        (
            'docs/Runbook_de_despliegue.md',
            'docs/guia-revisor-codex-windows.md',
            'docs/analisis',
            'docs/entregables',
            'docs/especificaciones/convencion-ramas.md',
            'docs/especificaciones/guia_git_integracion_prototype_develop.md',
        ),
    ),
)

def render_readme(text, component):
    review_heading = r'^## .*Revisión Automatizada de Pull Requests'
    match = re.search(review_heading, text, re.M)
    assert match
    text = text[:match.start()].rstrip().removesuffix('---').rstrip()
    if component == 'Frontend':
        text = '\n'.join(
            line for line in text.splitlines()
            if '](./docs/analisis/' not in line
        )
    return text.rstrip() + '\n'

def archived_docs_index(text):
    return '\n'.join(
        line for line in text.splitlines()
        if not any(marker in line for marker in ('| `analisis/`', '| `entregables/`', 'plantilla `.docx`'))
    ).rstrip() + '\n'

for component, directory, commit, omissions in RELEASES:
    repo = WORKSPACE / directory
    with TemporaryDirectory(prefix='cyrus-tlc-se-index-') as temp:
        env = dict(os.environ, GIT_INDEX_FILE=str(Path(temp) / 'index'))
        def git(*args, input=None, check=True):
            return subprocess.run(
                ('git', '-C', str(repo), *args),
                env=env, input=input, capture_output=True, text=True, check=check,
            )
        assert git('rev-parse', 'refs/cyrus/tlc-se-preflight/staging').stdout.strip() == commit
        git('read-tree', commit)
        indexed = git('ls-files').stdout.splitlines()
        for omit in (*COMMON_OMISSIONS, *omissions):
            omitted = [path for path in indexed if path == omit or path.startswith(omit + '/')]
            assert omitted, (component, omit)
            git('update-index', '--force-remove', '--', *omitted)
        readmes = {'README.md': render_readme(git('show', f'{commit}:README.md').stdout, component)}
        if component == 'Frontend':
            readmes['docs/README.md'] = archived_docs_index(git('show', f'{commit}:docs/README.md').stdout)
        for path, content in readmes.items():
            blob = git('hash-object', '-w', '--stdin', input=content).stdout.strip()
            git('update-index', '--cacheinfo', f'100644,{blob},{path}')
        tree = git('write-tree').stdout.strip()
        names = git('ls-tree', '-r', '--name-only', tree).stdout.splitlines()
        assert not any(re.search(r'(^|/)(AGENTS\.md|MSI-[A-Z]+-|.*\.jar$)', path, re.I) for path in names)
        result = git(
            'grep', '-liI', '-E',
            r'Co-Authored-By:|\b(Cyrus|Nemo|Samy|Kora|Brofist|Kz|Lalo|Pau|Tal[ií]a|ChatGPT|Codex|Claude|Pavilion|h310|srvqasas|buzon-secon)\b|AGENTS\.md|tools/review-pr\.sh|10\.100\.21\.24',
            tree, check=False,
        )
        assert result.returncode == 1, (component, result.stdout, result.stderr)
        assert git('diff', '--quiet', commit, tree, '--', 'src', 'pom.xml', 'package.json', 'package-lock.json',
                   'docker-compose.yml', 'Dockerfile', 'nginx.conf', 'tools/bd').returncode == 0
        if component == 'Backend':
            assert git('diff', '--quiet', commit, tree, '--', 'tools/migracion-legado/src',
                       'tools/migracion-legado/pom.xml', 'tools/migracion-legado/sql').returncode == 0
        for path, content in readmes.items():
            for link in re.findall(r'\]\((\./[^)]+)\)', content):
                target = (Path(path).parent / link).as_posix().split('#', 1)[0]
                assert any(name == target or name.startswith(target.rstrip('/') + '/') for name in names), (path, target)
        print(f'{component} QA {commit} árbol provisional {tree}')
        print(git('diff', '--name-status', commit, tree).stdout, end='')
