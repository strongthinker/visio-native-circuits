"""Read-only structural audit. Does not prove routing or application behavior."""
import argparse
import json
import math
from pathlib import Path
import posixpath
import re
import sys
import zipfile
import xml.etree.ElementTree as ET

NS = '{http://schemas.microsoft.com/office/visio/2012/main}'


def audit(path, thermal_style=False, prefixes=('Pipe_', 'V9_link_')):
    issues, pages = [], []
    with zipfile.ZipFile(path) as package:
        names = set(package.namelist())
        parsed = {}
        for name in names:
            if name.endswith(('.xml', '.rels')):
                parsed[name] = ET.fromstring(package.read(name))
        for name, root in parsed.items():
            if not name.endswith('.rels'):
                continue
            base = '' if name == '_rels/.rels' else name.rsplit('/_rels/', 1)[0]
            for rel in root:
                if rel.get('TargetMode') == 'External':
                    continue
                target = rel.get('Target', '')
                target = target[1:] if target.startswith('/') else posixpath.normpath(posixpath.join(base, target))
                if target not in names:
                    issues.append(f'{name}: missing relationship target {target}')
        for name in sorted(parsed):
            if not re.fullmatch(r'visio/pages/page\d+\.xml', name):
                continue
            root = parsed[name]
            shapes = list(root.iter(NS + 'Shape'))
            ids = [shape.get('ID') for shape in shapes]
            if len(ids) != len(set(ids)):
                issues.append(f'{name}: duplicate shape IDs')
            count = {'page': name, 'native_shapes': len(shapes), 'groups': 0, 'foreign_objects': len(list(root.iter(NS + 'ForeignData'))), 'classified_pipes': 0, 'arrows': 0, 'standard_1d_checked': 0}
            if count['foreign_objects']:
                issues.append(f'{name}: contains ForeignData; inspect whether diagrams rely on imported images/OLE')
            for shape in shapes:
                sid = shape.get('ID')
                cells = {cell.get('N'): cell for cell in shape.findall(NS + 'Cell')}
                def val(key, default=0):
                    return float(cells[key].get('V', default)) if key in cells else default
                count['groups'] += shape.get('Type') == 'Group'
                for cell in shape.iter(NS + 'Cell'):
                    for ref in re.findall(r'Sheet\.(\d+)!', cell.get('F', '')):
                        if ref not in ids:
                            issues.append(f'{name} shape {sid}: unresolved same-page reference {ref}; inspect master context')
                if 'BeginX' in cells and abs(val('Height')) < 1e-9 and abs(val('LocPinX') - val('Width') / 2) < 1e-8 and abs(val('LocPinY')) < 1e-9:
                    dx, dy = val('EndX') - val('BeginX'), val('EndY') - val('BeginY')
                    distance = math.hypot(dx, dy)
                    errors = [abs(val('PinX') - (val('BeginX') + val('EndX')) / 2), abs(val('PinY') - (val('BeginY') + val('EndY')) / 2), abs(val('Width') - distance)]
                    if distance > 1e-9:
                        errors.append(abs(math.remainder(val('Angle') - math.atan2(dy, dx), math.tau)))
                    count['standard_1d_checked'] += 1
                    if max(errors) > 1e-6:
                        issues.append(f'{name} shape {sid}: displayed transform disagrees with endpoint caches')
                if not shape.get('NameU', '').startswith(tuple(prefixes)):
                    continue
                count['classified_pipes'] += 1
                active = cells.get('LineColor') is not None and cells['LineColor'].get('V', '').lower() in ('#00b050', '#0070c0', '#ff0000')
                count['arrows'] += val('BeginArrow') != 0 or val('EndArrow') != 0
                if thermal_style:
                    expected = (2 if active else .72) / 72
                    if abs(val('LineWeight', -1) - expected) > 1e-8:
                        issues.append(f'{name} shape {sid}: expected {2 if active else .72} pt pipe weight')
            pages.append(count)
    return {'file': str(path), 'pages': pages, 'issues': issues, 'limitations': ['Cached values and package structure only; formulas are not evaluated.', 'Pipe style classification uses NameU prefixes; configure --pipe-prefix for other naming schemes.', 'No validation of thermodynamic feasibility, valve direction, exact duplicate geometry, or actual Visio/PPT behavior.']}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('file', type=Path)
    parser.add_argument('--thermal-style', action='store_true')
    parser.add_argument('--pipe-prefix', action='append', help='Repeat to override default pipe NameU prefixes')
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    result = audit(args.file, args.thermal_style, args.pipe_prefix or ('Pipe_', 'V9_link_'))
    output = json.dumps(result, ensure_ascii=False, indent=2)
    if args.output:
        args.output.write_text(output, encoding='utf-8')
    print(output)
    return 1 if result['issues'] else 0


if __name__ == '__main__':
    sys.exit(main())
