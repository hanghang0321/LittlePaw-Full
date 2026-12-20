"""Offline recheck of released SMT80 files using A2.5 engineering references."""
from pathlib import Path
import argparse, hashlib, subprocess, sys, shutil
def main():
    p=argparse.ArgumentParser()
    p.add_argument('--pcb-dir',type=Path,required=True,help='PCB folder containing KiCad/ and Panel80/')
    p.add_argument('--out',type=Path,required=True,help='New output folder outside PCB/')
    a=p.parse_args()
    root=Path(__file__).resolve().parent
    ref=root/'reference'
    board=a.pcb_dir.resolve()
    out=a.out.resolve()
    if out.is_relative_to(board):raise ValueError('Choose output outside production directory')
    panel=board/'Panel80'
    native=board/'KiCad'/'LittlePaw.kicad_pcb'
    if hashlib.sha256(native.read_bytes()).hexdigest()!='2fc477b91cf653ec73369e06a2c84a9e834b94d612ff8f34ce603f394c2525c0':
        raise ValueError('Native PCB changed. Use production_audit.py and an updated schematic export.')
    gerber,=panel.glob('*Gerber*.zip')
    out.mkdir(parents=True,exist_ok=False)
    src=out/'reference_copy'
    (src/'KiCad').mkdir(parents=True)
    pp=src/'KiCad'/native.name
    shutil.copyfile(native,pp)
    for name in ('drc.json','erc.json','refill.json'):shutil.copyfile(ref/name,src/name)
    common=['--pcb',pp,'--gerber',gerber,'--bom',panel/'BOM.csv','--cpl',panel/'CPL.csv']
    runner=[sys.executable,'-B','-X','utf8','-u']
    subprocess.run([*runner,root/'production_audit.py',*common,'--orientation',ref/'实料定位对照.csv',
                    '--catalog',ref/'catalog-75.csv','--netlist',ref/'nets.xml','--selection',ref/'selection.json',
                    '--signals','--contracts','--out',out/'design'],check=True)
    subprocess.run([*runner,root/'negative_checks.py',*common,'--out',out/'fault_injection'],check=True)
if __name__=='__main__':main()
