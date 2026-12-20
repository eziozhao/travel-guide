"""Compare two complete Notion fetches against predeclared, literal Markdown edits."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

from components import need, string
from notion_markdown import page_id


def body(record, target):
    need(page_id(record['id'])==target and not record.get('has_more') and not record.get('truncated'),
         '页面目标不符或回读不完整')
    if record.get('url'):
        need(page_id(record['url'])==target, '目标链接不符')
    raw = string(record['text'])
    header = re.search(r'<page\b[^>]*\burl="([^"]+)"',raw)
    need(header and page_id(header[1])==target and raw.count('<content>')==1 and
         raw.count('</content>')==1 and raw.rstrip().endswith('</page>') and
         not re.search(r'<(?:truncated|unknown)\b',raw), '需要完整的 Notion 页面正文')
    return string(raw.partition('<content>')[2].partition('</content>')[0])


def compare(before, after, edits, target):
    target = page_id(target)
    old, new = body(before,target), body(after,target)
    need(isinstance(edits,list) and edits, '须提供写入前确定的 content_updates 数组')
    for key in ('title','icon','cover','full_width','small_text','verification'):
        need((key in before)==(key in after) and before.get(key)==after.get(key),
             '正文之外也有变化，请检查 '+key)
    spans = []
    for i,item in enumerate(edits,1):
        need(isinstance(item,dict) and not item.get('replace_all_matches'), '请将重复目标拆成唯一片段')
        src, dst = string(item['old_str']), item['new_str']
        need(isinstance(dst,str) and dst!=src and old.count(src)==1,
             f'第 {i} 处原文不唯一、未找到或无改动')
        pos = old.index(src)
        spans.append((pos,pos+len(src),dst))
    pos, chunks = 0, []
    for start,end,dst in sorted(spans):
        need(start>=pos, '声明的改动范围重叠')
        chunks.extend((old[pos:start],dst))
        pos = end
    expected = ''.join(chunks)+old[pos:]
    need(old!=new and expected==new,'正文未按预期保存或有额外差异，请保留现场并人工核对')
    return dict(scope='notion_content',target=target,changes=len(edits),content_matches=True,
                delivery_ready=False,full_review='not_run',
                cover_present=bool(after['cover']) if 'cover' in after else None,
                before_sha256=sha256(old.encode()).hexdigest(),after_sha256=sha256(new.encode()).hexdigest())


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('before','after','edits'):
        parser.add_argument(name,type=Path)
    parser.add_argument('--target',required=True)
    args=parser.parse_args()
    try:
        values=[json.loads(p.read_text(encoding='utf-8-sig')) for p in (args.before,args.after,args.edits)]
        result=compare(*values,args.target)
    except (OSError,ValueError,KeyError,TypeError,AttributeError) as exc:
        print(json.dumps(dict(content_matches=False,delivery_ready=False,error=str(exc)),ensure_ascii=False),file=sys.stderr)
        return 1
    print(json.dumps(result,ensure_ascii=False,indent=2))
    return 0


if __name__=='__main__':
    sys.exit(main())
