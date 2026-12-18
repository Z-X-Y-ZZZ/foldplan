#!/usr/bin/env python3
"""Verify explicit IANA zone names are not aliases to a host's default settings."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
from zoneinfo import TZPATH


def same(observed, expected, context):
    if observed != expected:
        raise AssertionError(f"{context}: {observed!r} != {expected!r}")


def source_tzif(zone):
    for search in TZPATH:
        p=Path(search)/zone
        if p.is_file() and p.read_bytes().startswith(b"TZif"):
            return p
    raise SystemExit(f"Missing system IANA zone {zone} needed for this test")


def run(executable, profile):
    normal={'Etc/UTC','America/New_York','Etc/GMT+5'}
    named_zones={z:source_tzif(z) for z in sorted(normal | {'Factory'})}
    rows=[]
    with TemporaryDirectory(prefix='foldplan-nominal-') as d:
        work=Path(d)
        for label, choice in [('host_utc','Etc/UTC'),('host_eastern','America/New_York')]:
            search=work/label; search.mkdir()
            for key,p in named_zones.items():
                out=search/key;out.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(p,out)
            for alias in ('Local','localtime','posixrules'):
                shutil.copyfile(named_zones[choice],search/alias)
            for zone in ('Local','localtime','posixrules','Factory','America/New_York','Etc/UTC','Etc/GMT+5'):
                manifest={'apiVersion':'batch/v1','kind':'CronJob','metadata':{'name':'nominal-review'},
                          'spec':{'schedule':'30 2 9 3 *','timeZone':zone,'jobTemplate':{'spec':{'template':{'spec':{
                              'restartPolicy':'Never','containers':[{'name':'placeholder','image':'demo.invalid/inert:0'}]}}}}}}
                src=work/'cronjob.json';src.write_text(json.dumps(manifest),encoding='utf-8')
                env={k:v for k,v in os.environ.items() if not k.startswith('PYTHON')}
                env.update(PYTHONTZPATH=str(search),PYTHONNOUSERSITE='1',TZ='UTC')
                for mode in ('manifest','manual'):
                    args=['--cronjob',str(src)] if mode=='manifest' else ['--zone',zone,'--at','02:30']
                    p=subprocess.run([executable,*args,'--from','2025-03-09','--through','2025-03-09','--format','json'],
                                     env=env,cwd=work,capture_output=True,check=False,timeout=8)
                    is_special=zone not in normal
                    reference=choice if zone not in named_zones else zone
                    expected=2 if profile=='fixed' and is_special else int(reference=='America/New_York')
                    same(p.returncode,expected,f'{label}/{zone}/{mode} exit')
                    if expected==2:
                        same(p.stdout,b'',f'{label}/{zone}/{mode} fail-closed stdout')
                        message=b'placeholder' if zone=='Factory' else b'host-dependent'
                        if message not in p.stderr or b'IANA' not in p.stderr: raise AssertionError(p.stderr)
                        counts=None
                    else:
                        row=json.loads(p.stdout)
                        counts=row['counts']
                        same(sum(counts.values()),1,f'{label}/{zone}/{mode} date selection')
                        same(counts['gap'],expected,f'{label}/{zone}/{mode} gap')
                        same(p.stderr,b'',f'{label}/{zone}/{mode} unexpected diagnostic')
                    rows.append({'tzpath_fixture':label,'zone':zone,'mode':mode,'exit':p.returncode,'counts':counts})
    return {'profile':profile,'zoneinfo_fixture_sha256':{z:sha256(p.read_bytes()).hexdigest() for z,p in named_zones.items()},'cases':rows}


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('foldplan',type=Path,help='installed foldplan executable from the candidate wheel')
    p.add_argument('profile',choices=['original','fixed'])
    a=p.parse_args()
    print(json.dumps(run(str(a.foldplan.resolve()),a.profile),indent=2,sort_keys=True))
