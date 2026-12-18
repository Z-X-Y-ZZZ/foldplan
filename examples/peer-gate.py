"""Independently validate a Foldplan candidate's public manual + CronJob CLI.
Use: python3 paired_gate.py /path/to/venv/bin/foldplan /path/to/cronjob-monthly.json outdir
Requires Linux system zoneinfo, optional standalone tzdata package for CET cross-check.
A failed expectation exits nonzero; output JSON preserves requests and both exit codes.
"""
import json, os, pathlib, shutil, subprocess, sys
from importlib import resources
P=pathlib.Path
cli,source,out=map(lambda x:P(x).resolve(), sys.argv[1:4])
out.mkdir(exist_ok=True)
manifest=json.loads(source.read_text())
rows=[]
def invoke(mode,category,tz,day,at,want_exit,want_status,env=None,instants=None,want_error=False):
    common=['--from',day,'--through',day,'--format','json']
    if mode=='manual':
        args=['--zone',tz,'--at',at,*common]
    else:
        hour,minute=map(int,at.split(':')); manifest['spec'].update(schedule=f'{minute} {hour} * * *',timeZone=tz)
        file=out/'single-manifest.json'
        file.write_text(json.dumps(manifest))
        args=['--cronjob',str(file),*common]
    p=subprocess.run([str(cli),*args],capture_output=True,text=True,env={**os.environ,**(env or {})})
    data=json.loads(p.stdout) if p.stdout.strip() else {}
    actual=data.get('occurrences', [{}])[0]
    rg=[i['utc'] for i in actual.get('instants',[])]
    note=p.stderr.strip().splitlines()[-1:] or []
    ok=(p.returncode==want_exit and actual.get('status')==want_status and (instants is None or rg==instants)
        and (not want_error or bool(note and 'not found' not in note[0] and 'Traceback' not in p.stderr)))
    rows.append(dict(mode=mode,category=category,zone=tz,day=day,at=at,returncode=p.returncode,status=actual.get('status'),instants=rg,diagnostic=note,pass_=ok))
for actual_source in ('UTC','America/New_York'):
    custom=out/('host-'+actual_source.replace('/','-'))
    custom.mkdir(exist_ok=True)
    for key in ('Local','lOcAl','localtime','LOCALTIME','posixrules','POSIXRULES','Factory'):
        shutil.copy(P('/usr/share/zoneinfo')/actual_source,custom/key)
    for key in ('Local','lOcAl','localtime','LOCALTIME','posixrules','POSIXRULES','Factory'):
        for mode in ('cronjob','manual'):
            invoke(mode,actual_source,key,'2025-03-09','02:30',2,None,{'PYTHONTZPATH':str(custom)},want_error=True)
for mode in ('cronjob','manual'):
    for key in ('localtime','posixrules','Factory'):
        if (P('/usr/share/zoneinfo')/key).is_file():
            invoke(mode,'actual-system-has-entry',key,'2025-03-09','02:30',2,None,want_error=True)
    for zone,day,at,rc,status,instants in [
        ('Etc/Universal','2025-03-09','02:30',0,'unique',['2025-03-09T02:30:00Z']),
        ('Asia/Chongqing','2025-03-09','02:30',0,'unique',['2025-03-08T18:30:00Z']),
        ('Etc/GMT+4','2025-03-09','02:30',0,'unique',['2025-03-09T06:30:00Z']),
        ('America/New_York','2025-03-09','02:30',1,'gap',[]),
        ('Australia/Lord_Howe','2025-04-06','01:45',1,'fold',['2025-04-05T14:45:00Z','2025-04-05T15:15:00Z']),
    ]: invoke(mode,'real-system-db',zone,day,at,rc,status,instants=instants)
    try:
        db=resources.files('tzdata').joinpath('zoneinfo')
        if db.joinpath('CET').is_file():
            invoke(mode,'tzdata-package','CET','2025-03-30','02:30',1,'gap',{'PYTHONTZPATH':str(db)},instants=[])
    except ModuleNotFoundError:
        pass
(out/'paired-gate.json').write_text(json.dumps(rows,indent=2)+'\n')
print(f'{sum(r["pass_"] for r in rows)}/{len(rows)} checks passed.')
for r in rows:
    if not r['pass_']: print(r)
sys.exit(not all(r['pass_'] for r in rows))
