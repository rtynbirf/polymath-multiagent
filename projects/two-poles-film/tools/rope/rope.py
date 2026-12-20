#!/usr/bin/env python3
"""ROPE — верёвка-журнал. Узел принимается только за удавшуюся пробу.
  rope.py check <файл>      найти набивку: заглушки, повторы, размноженные шаблоны
  rope.py knot  "проба" "результат" "доказательство"   дописать узел в ROPE_LOG.jsonl
  rope.py verify            проверить, что в журнале нет узлов без доказательства
"""
import sys,re,json,csv,hashlib,collections,time,os
PH=re.compile(r'^(Теорема|Правило|Аксиома|Гипотеза|Проблема|Задача|Глава|Формула|Метод|Постулат|Предложение|Таблица|Класс|Тип|Item|TODO)\s*[\dIVX.]+(\s*\(.*\))?$')
def norm(s): return re.sub(r'«[^»]*»','«X»',re.sub(r'\s+',' ',s.strip().lower()))
def verdict(total,fake,uniq_ratio):
    return 'ЧЕСТНО' if fake==0 and uniq_ratio>0.6 else ('НАБИВКА' if uniq_ratio<0.2 or fake/total>0.2 else 'ЕСТЬ НАБИВКА')
def check_html_or_csv(path):
    t=open(path,encoding='utf-8').read()
    if path.endswith('.csv'):
        rows=[r[3] for r in list(csv.reader(t.splitlines()))[1:]]
    else:
        rows=[re.sub('<[^>]+>','',x) for x in re.findall(r'<td class="result">(.*?)</td>',t,re.S)]
    fake=sum(1 for r in rows if PH.match(r.strip()))
    c=collections.Counter(rows); dup=sum(v-1 for v in c.values())
    return dict(rows=len(rows),placeholders=fake,exact_repeats=dup,unique_ratio=round(len(c)/len(rows),3))
def check_catalog(path):
    j=json.load(open(path,encoding='utf-8'))
    A=j['algorithms'] if isinstance(j,dict) else j
    tm=collections.Counter(tuple(norm(s['action']) for s in a['steps']) for a in A)
    return dict(items=len(A),step_templates=len(tm),biggest_template=tm.most_common(1)[0][1],unique_ratio=round(len(tm)/len(A),3))
def main():
    a=sys.argv[1:]
    if not a: print(__doc__); return
    if a[0]=='check':
        p=a[1]
        r=check_catalog(p) if p.endswith('.json') else check_html_or_csv(p)
        total=r.get('rows',r.get('items')); fake=r.get('placeholders',0)
        r['verdict']=verdict(total,fake,r['unique_ratio']); print(json.dumps(r,ensure_ascii=False))
    elif a[0]=='knot':
        if len(a)<4 or not a[3].strip(): sys.exit('узел без доказательства не завязывается')
        k=dict(t=time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()),tried=a[1],result=a[2],evidence=a[3])
        prev=open('ROPE_LOG.jsonl').read().splitlines()[-1] if os.path.exists('ROPE_LOG.jsonl') else ''
        k['prev']=hashlib.sha256(prev.encode()).hexdigest()[:12]
        open('ROPE_LOG.jsonl','a').write(json.dumps(k,ensure_ascii=False)+'\n')
    elif a[0]=='verify':
        bad=0;prev=''
        for i,l in enumerate(open('ROPE_LOG.jsonl').read().splitlines(),1):
            k=json.loads(l)
            ok=k.get('evidence','').strip() and k['prev']==hashlib.sha256(prev.encode()).hexdigest()[:12]
            if not ok: bad+=1; print('узел',i,'не держится')
            prev=l
        print('держатся все' if not bad else f'не держится: {bad}')
main()
