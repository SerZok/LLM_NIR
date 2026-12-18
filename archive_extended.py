"""Store the measured runs and validate all archived inputs against the report."""
import argparse
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, Path as ZipPath
from verify_extended import verify


def archive(report,roots):
    target = report/'evidence.zip'
    with ZipFile(target,'x',ZIP_DEFLATED) as z:
        for root in roots:
            if not (root/'results.json').is_file():
                raise ValueError(f'Incomplete experiment in {root}')
            for p in sorted(root.rglob('*')):
                if p.is_file() and p.suffix in ('.json','.cpp','.xml'):
                    z.write(p,p.relative_to(root.parent))
    with ZipFile(target) as z:
        if (bad:=z.testzip()) is not None:
            raise ValueError(bad)
        verify(report,ZipPath(z))


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('report',type=Path)
    parser.add_argument('roots',nargs='+',type=Path)
    args = parser.parse_args()
    archive(args.report,args.roots)

