"""Checks the test font against the original on any Urdu text file. Needs hb-shape (brew install harfbuzz).

Normal text must shape exactly as in Noto; words ending in ب پ ت ٹ ث ک گ must stretch and change nothing else.
For س ش the letter before may change shape too (its tail joins the long stroke); everything else must stay the same.
Run from the project folder: python3 font/check.py some-text.json
"""
import re,subprocess,sys,glob
src=sys.argv[1]
t=open(src,encoding='utf-8').read()
words=sorted({w.strip('\u200c') for w in re.findall(r'[\u0620-\u065f\u0670-\u06d3\u200c]{2,}',t)}-{''})
A='font/source/NotoNastaliqUrdu[wght].ttf';B='font/dist/UrduKashidaNastaliq-Regular.ttf'
def shape(f,lines,x=()):
    r=subprocess.run(['hb-shape','--no-clusters',*x,f],input='\n'.join(lines).encode(),capture_output=True,env={'LC_ALL':'en_US.UTF-8','PATH':'/opt/homebrew/bin'})
    if r.returncode:print(r.stderr[:300])
    return r.stdout.decode().splitlines()
lines=[l for l in re.findall(r'[\u0620-\u065f\u0670-\u06d3\u200c ،؟]{12,}',t)]
for n,x in(('words',words),('lines',lines)):
    a,b=shape(A,x),shape(B,x);assert len(a)==len(b)==len(x),(len(a),len(b),len(x))
    d=[(w,p,q) for w,p,q in zip(x,a,b) if p!=q];print(n,len(x),'different from original:',len(d));[print(i) for i in d[:3]]
bare=lambda w:re.sub('[\u064b-\u0670]','',w)
# After a seen, the tatweels belong to the seen, so those words are checked further down.
ends=[w for w in words if len(w)>1 and w[-1] in 'بپتٹثکگ' and not (w[-1] not in 'کگ' and bare(w)[-2:-1] in ('س','ش'))]
print('words ending in ب پ ت ٹ ث ک گ:',len(ends))
base=shape(B,ends);bad={};adv=lambda s:sum(int(v) for v in re.findall(r'\+(-?\d+)',s))
name=lambda g:re.split('[+@]',g)[0]
G=lambda s:s.strip('[]').split('|')
for n in range(1,8):
    st=shape(B,[w[:-1]+'ـ'*n+w[-1] for w in ends]);k=min(n,5)
    for w,p,q in zip(ends,base,st):
        P=G(p);Q=[g for g in G(q) if not g.startswith('Tatweel')]
        i=next((i for i,g in enumerate(P) if g.startswith(('Behx','Kaf','Gaf')) and ('Fin' in g or 'Sep' in g)),None)
        why=None
        if i is None:why='no letter body '+p[:80]
        elif f'.k{k}' not in q:why='not stretched'
        elif adv(q)-adv(p)!=150*k:why=f'width {adv(q)-adv(p)}'
        elif len(P)!=len(Q) or P[i+1:]!=Q[i+1:]:why='rest of word changed'
        elif name(P[i])!=name(Q[i]).replace(f'.k{k}',''):why='different variant'
        if why:bad.setdefault(why[:24],{}).setdefault(w,(n,p,q))
for y,ws in bad.items():
    print(y,len(ws),list(ws)[:14]);w=next(iter(ws));print('  ',ws[w])
print('stretch failures:',sum(len(w) for w in bad.values()))

# Seen: tatweels after it at the start or middle of a word, before it at the end.
base_name=lambda g:re.split('[+@]',g)[0]
def letters(l):
    return [g for g in map(base_name,G(l)) if not g.startswith(('Tatweel','sp')) ][::-1]
is_mark=lambda g:'NS' in g or 'Pre' in g or 'Mk' in g or g.startswith('YB')
same_kaf=lambda a,b:a[:3] in ('Kaf','Gaf') and a[:6]==b[:6]  # kaf and gaf pick an arm to suit the next letter
spots=[]
for w in words:
    for m in re.finditer('[سش]',w):
        i=m.end();j=i
        while j<len(w) and '\u064b'<=w[j]<='\u0670':j+=1
        spots.append((w,m.start(),j,j==len(w)))
plain=shape(B,[w for w,*_ in spots]);seen_bad={};done=0;refused=0
for n in (1,3,5,7):
    st=shape(B,[w[:i]+'ـ'*n+w[i:] if last else w[:j]+'ـ'*n+w[j:] for w,i,j,last in spots]);k=min(n,5)
    for (w,i,j,last),p,q in zip(spots,plain,st):
        P,Q=letters(p),letters(q)
        grown=[x for x,g in enumerate(Q) if g.endswith(f'.k{k}')]
        diff=[x for x,(a,b) in enumerate(zip(P,Q)) if a!=b and not is_mark(a) and not same_kaf(a,b)]
        why=None
        if not grown:
            refused+=1
            if last:why='final seen did not stretch'
            elif diff:why='changed without stretching'
        elif len(grown)==1 and not last and Q[grown[0]].startswith(('Behx','Kaf','Gaf')) and 'Fin' in Q[grown[0]]:refused+=1  # the tatweel sits before a final letter
        elif len(grown)>1 or not Q[grown[0]].startswith('Seen'):why='wrong letter stretched'
        elif len(P)!=len(Q):why='letter count'
        else:
            done+=1;at=grown[0]
            before=[x for x in range(at) if not is_mark(P[x])][-1:]
            if set(diff)-{at,*before}:why='other letters changed'
        if why:seen_bad.setdefault(why,{}).setdefault(w,(n,p,q))
for y,ws in seen_bad.items():
    print(y,len(ws),list(ws)[:12]);w=next(iter(ws));print('  ',ws[w])
print('seen: places',len(spots),'stretched',done//4,'left alone',refused//4,'failures:',sum(len(w) for w in seen_bad.values()))
