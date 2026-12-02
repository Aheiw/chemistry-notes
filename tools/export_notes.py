"""Export the chemistry folder, resolving Dataview queries for Quartz without external dependencies."""
from pathlib import Path
import argparse, collections, json, re, hashlib
from datetime import datetime

PROJECT = Path(__file__).resolve().parents[1]
PREFIX = 'Aheiw/化学/'
MODULE_DIR_MAP = {
    '模块一 氧化还原反应': '01 模块一 氧化还原反应',
    '模块二 离子反应': '02 模块二 离子反应',
    '模块三 元素化学': '03 模块三 元素化学',
    '模块四 物质结构、周期表、周期律': '04 模块四 物质结构、周期表、周期律',
    '模块五 阿伏伽德罗常数': '05 模块五 阿伏伽德罗常数',
    '模块六 基础无机课本实验': '06 模块六 基础无机课本实验',
}


def parse_frontmatter(meta_text):
    meta = {}
    current_list_key = None
    for raw_line in meta_text.splitlines():
        if not raw_line.strip():
            continue
        if raw_line.startswith('  - ') or raw_line.startswith('- '):
            if current_list_key is not None:
                val = raw_line.split('-', 1)[1].strip()
                meta.setdefault(current_list_key, []).append(val)
            continue
        if ':' in raw_line:
            k, v = raw_line.split(':', 1)
            k = k.strip()
            v = v.strip()
            if v == '':
                current_list_key = k
                meta[k] = []
            else:
                current_list_key = None
                if (v.startswith('"') and v.endswith('"')) or (v.startswith("'") and v.endswith("'")):
                    v = v[1:-1]
                meta[k] = v
    return meta


def dump_frontmatter(meta):
    lines = ['---']
    for k, v in meta.items():
        if isinstance(v, list):
            lines.append(f'{k}:')
            for item in v:
                lines.append(f'  - {item}')
        else:
            s = str(v)
            if any(ch in s for ch in (':', '#', '"', "'", '{', '}', '[', ']')):
                s = json.dumps(s, ensure_ascii=False)
            lines.append(f'{k}: {s}')
    lines.append('---')
    return '\n'.join(lines) + '\n'


def split_note(p):
    s = p.read_text(encoding='utf-8-sig').replace('\r\n', '\n')
    if s.startswith('---\n'):
        parts = s.split('---\n', 2)
        if len(parts) == 3:
            return parse_frontmatter(parts[1]), parts[2]
    return {}, s


def cell(s):
    return str(s).replace('|', '&#124;').replace('\n', ' ')


def table(headers, rows):
    return '\n'.join(
        ['| ' + ' | '.join(headers) + ' |', '| ' + ' | '.join('---' for _ in headers) + ' |']
        + ['| ' + ' | '.join(map(cell, row)) + ' |' for row in rows]
    )


def query_table(query, source):
    m = re.search(r'FROM "([^"\n]+)"', query)
    if not m or not m[1].startswith(PREFIX):
        raise ValueError('Unrecognized Dataview source: ' + query)
    folder = source / m[1][len(PREFIX):]
    records = []
    for p in folder.rglob('*.md'):
        meta, _ = split_note(p)
        if meta.get('章节') or meta.get('章序'):
            records.append(dict(meta, p=p))
    records.sort(key=lambda r: (str(r.get('章序', '')), r['p'].stem))
    link = lambda r: '[[' + r['p'].stem + ']]'
    if 'GROUP BY 章节' in query:
        groups = collections.defaultdict(list)
        for r in records:
            groups[r.get('章节', '')].append(r)
        rows = [(k, '、'.join(link(r) for r in group)) for k, group in groups.items()]
        return table(['章节', '知识笔记'], rows)
    if 'dateformat(file.mtime' in query:
        recent = sorted(records, key=lambda r: r['p'].stat().st_mtime, reverse=True)[:8]
        return table(['笔记', '修改时间'], [(link(r), datetime.fromtimestamp(r['p'].stat().st_mtime).strftime('%m-%d %H:%M')) for r in recent])
    if '概述 AS "核心内容"' in query or '概述 AS 核心内容' in query:
        return table(['笔记', '所属章节', '类型', '核心内容'], [(link(r), r.get('章节', ''), r.get('类型', ''), r.get('概述', '')) for r in records])
    raise ValueError('Unrecognized Dataview query: ' + query)


def homepage_link(m):
    embed, target = m.group(1), m.group(2)
    base, *alias = target.split('|', 1)
    name, *anchor = base.split('#', 1)
    if name in ('00 化学知识库', '00 化学知识库.md', '化学知识库', '化学知识库.md'):
        base = 'index' + ('#' + anchor[0] if anchor else '')
        return embed + '[[' + base + '|' + (alias[0] if alias else '化学知识库') + ']]'
    return m.group(0)


def export(source):
    source = source.resolve()
    home_file = source / '00 化学知识库.md'
    if not home_file.is_file():
        raise ValueError('Expected the chemistry folder containing 00 化学知识库.md')
    dest = PROJECT / 'content'
    dest.mkdir(exist_ok=True)
    manifest_path = PROJECT / '.quartz-cache/chemistry-export.json'
    old = json.loads(manifest_path.read_text(encoding='utf-8')) if manifest_path.exists() else {}
    files = {}
    queries = 0
    for p in source.rglob('*'):
        if not p.is_file() or p.suffix not in ('.md', '.canvas', '.png', '.jpg', '.jpeg', '.gif', '.webp', '.svg', '.pdf'):
            continue
        rel = p.relative_to(source)
        if any(part.startswith('.') for part in rel.parts):
            continue
        if rel.parts and rel.parts[0] in MODULE_DIR_MAP:
            rel = Path(MODULE_DIR_MAP[rel.parts[0]], *rel.parts[1:])
        if p.name == '00 化学知识库.md':
            rel = Path('index.md')
        if p.suffix == '.md':
            meta, body = split_note(p)
            def convert(m):
                nonlocal queries
                queries += 1
                return query_table(m[1], source) + '\n'
            body = re.sub(r'```dataview\s*\n(.*?)```', convert, body, flags=re.S)
            if '```dataview' in body:
                raise ValueError('Unresolved Dataview block: ' + str(p))
            body = body.replace(PREFIX, '')
            body = re.sub(r'(!?)\[\[([^\]]+)\]\]', homepage_link, body)
            h = re.search(r'^# (.+)\n', body, re.M)
            meta['title'] = h[1] if h else p.stem
            if h:
                body = body[:h.start()] + body[h.end():]
            files[rel.as_posix()] = (dump_frontmatter(meta) + body.lstrip()).encode('utf-8')
        elif p.suffix == '.canvas':
            canvas = json.loads(p.read_text(encoding='utf-8'))
            for node in canvas.get('nodes', []):
                if node.get('file', '').startswith(PREFIX):
                    node['file'] = node['file'][len(PREFIX):]
                if node.get('file') == '00 化学知识库.md':
                    node['file'] = 'index.md'
            files[rel.as_posix()] = (json.dumps(canvas, ensure_ascii=False, indent=2) + '\n').encode('utf-8')
        else:
            files[rel.as_posix()] = p.read_bytes()
    for rel in set(old) - set(files):
        stale = (dest / rel).resolve()
        if not stale.is_relative_to(dest.resolve()):
            raise ValueError('Invalid export path')
        if stale.is_file() and hashlib.sha256(stale.read_bytes()).hexdigest() == old[rel]:
            stale.unlink()
    for d in sorted((p for p in dest.rglob('*') if p.is_dir()), key=lambda x: len(x.parts), reverse=True):
        if not any(d.iterdir()):
            d.rmdir()
    for rel, data in files.items():
        target = dest / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps({rel: hashlib.sha256(b).hexdigest() for rel, b in files.items()}, ensure_ascii=False, indent=2), encoding='utf-8')
    report = dict(markdown=sum(p.endswith('.md') for p in files), canvas=sum(p.endswith('.canvas') for p in files), images=sum(p.endswith(('.png', '.jpg')) for p in files), dataview_tables=queries)
    print(json.dumps(report, ensure_ascii=True))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--source', type=Path, required=True)
    export(parser.parse_args().source)
