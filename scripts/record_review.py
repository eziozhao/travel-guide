"""Record one observed UI result, tied to a specific target and revision."""
import argparse
import json
from pathlib import Path
from components import need, string


def record(review, target, revision, number, status, note):
    need(review['target']==target and review['revision']==revision,'目标或版本已变化，请重新核对')
    need(status in ('pass','fail'),'请记录 pass 或 fail')
    need(len(string(note).strip())>=6 and note.lower().strip() not in ('pending','failed'),'写下具体所见或截图位置')
    keys = [k for k in review['observations'] if k.split(' ',1)[0]==f'{number:03d}']
    need(len(keys)==1,'实测编号不存在或重复')
    key = keys[0]
    review['observations'][key] = status
    review.setdefault('notes',{})[key] = note
    return key


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('file',type=Path)
    parser.add_argument('number',type=int)
    parser.add_argument('status',choices=['pass','fail'])
    parser.add_argument('note')
    parser.add_argument('--target',required=True)
    parser.add_argument('--revision',required=True)
    args = parser.parse_args()
    if args.file.name.endswith('.template.json'):
        parser.error('请先复制模板，保留原件')
    obj = json.loads(args.file.read_text(encoding='utf-8'))
    key = record(obj,args.target,args.revision,args.number,args.status,args.note)
    tmp = args.file.with_name(args.file.name+'.new')
    with tmp.open('x',encoding='utf-8') as f:
        json.dump(obj,f,ensure_ascii=False,indent=2)
        f.write('\n')
    tmp.replace(args.file)
    print(key,args.status)
