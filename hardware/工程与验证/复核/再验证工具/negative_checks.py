"""In-memory fault injection. Does not write any faulty CAM/assembly files."""
from production_audit import *
from circuit_contracts import contracts
import assembly_check as ac
from unittest.mock import patch
from copy import deepcopy
import tempfile

def run(a):
    pcb,path=a.pcb,a.gerber
    out=a.out.resolve()
    out.mkdir(parents=True,exist_ok=False)
    core.BASE=out
    default={'failures':[],'notes':[]}
    h=deepcopy(default)
    pads,routes,vias,unit,chips,zones=read_kicad(h,pcb)
    gg,draw,dr,panel=read_cam(h,path)
    inside=panel_proof(h,panel,unit,draw,dr,a.bom.parent)
    default['panel']=h['panel']
    match_sources(gg,draw,inside,pads,routes,vias)
    cu=[expose(draw[k]) for k in CU]
    physical(h,cu,dr,pads,routes,write_network=False)
    graph_sanity(h,0,unit)
    assert not h['failures'],h['failures']
    results={}
    def result(label,evidence):
        assert evidence,label
        results[label]=evidence
    x1,y1=kcoord(108.225,95);x2,y2=kcoord(108.525,95)
    inputs=[('L1 bridge across D_N/D_P',cu[0].union(capsule((x1,y1),(x2,y2),.10)),dr),
            ('L1 open only D_P',cu[0].difference(box(x1-.095,y1-.07,x1+.095,y1+.07)),dr),
            ('D_P removed transition drill',cu[0],[d for d in dr if not (d.net=='D_P'and d.p[0]>47)])]
    for index,(label,top,holes) in enumerate(inputs):
        hh=deepcopy(default)
        physical(hh,[top,*cu[1:]],holes,pads,routes,write_network=False)
        graph_sanity(hh,0,unit)
        q=hh['connectivity']
        assert hh['failures'],label
        if index==0:result(label,[v for v in q['shorts'].values()if sorted(v)==['D_N','D_P']])
        else:result(label,q['opens'].get('D_P'))
    # A false GND connection in a native U5 exposed pad is an assignment
    # error even when a simple airwire check could not show the problem.
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        core.BASE=Path(tmp)
        hh=deepcopy(default);bom=ac.assembly(hh,chips,a.bom,a.cpl)
        assert not hh['failures'],hh['failures']
        for mode in ('orientation','offset','missing part ID'):
            table=ac.table
            def bad_table(filename):
                rows=table(filename)
                if filename==a.cpl:
                    row=unique(q for q in rows if q[0]=='Q1')
                    if mode=='orientation':row[4]=str((float(row[4])+180)%360)
                    if mode=='offset':row[1]=str(float(row[1].removesuffix('mm'))+.25)+'mm'
                if filename==a.bom and mode=='missing part ID':
                    row=unique(q for q in rows if q[1]=='R32');row[3]=''
                return rows
            with patch.object(ac,'table',bad_table):
                hh=deepcopy(default);ac.assembly(hh,chips,a.bom,a.cpl)
                result(mode,hh['failures'])
        for fault in ('U5-11 grounded','R78 wrong pads','R32 wrong code'):
            cc=deepcopy(chips);bb=deepcopy(bom);hh=deepcopy(default)
            for p in cc['U5']['pads']:
                if p['pin']=='11'and fault.startswith('U5'):p['net']='GND'
            if fault.startswith('R78'):
                for p in cc['R78']['pads']:
                    if p['pin']=='2':p['layers']+=' Paste'
                    elif p['pin']=='3':p['layers']=p['layers'].replace('Paste','')
            if fault.startswith('R32'):bb['R32'][3]='C17168'
            contracts(hh,cc,bb,routes,vias)
            result(fault,hh['failures'])
    core.BASE=out
    for k in [MASK[0],PASTE[3]]:
        hh=deepcopy(default);damaged=dict(draw)
        damaged[k]=draw[k][1:]
        try:paste_mask_proof(hh,damaged,pads,chips,unit,pcb)
        except AssertionError as exc:
            result('deleted opening '+k,{'assert':str(exc)[:200]});continue
        result('deleted opening '+k,hh['failures'])
    try:match_sources(gg,draw,[d for d in inside if d.net!='D_P'],pads,routes,vias)
    except AssertionError as exc:result('missing D_P Excellon drills',{'assert':str(exc)[:200]})
    else:raise RuntimeError('missed drill fault')
    h={'pcb_sha256':sha(pcb.read_bytes()),'gerber_sha256':sha(path.read_bytes()),
       'bom_sha256':sha(a.bom.read_bytes()),'cpl_sha256':sha(a.cpl.read_bytes()),
       'all_expected_faults_detected':True,'labels_and_evidence':results,'test_count':len(results)}
    save('negative.json',h)
    print(len(results),'expected faults detected',list(results))
if __name__=='__main__':
    p=argparse.ArgumentParser()
    for key in ('pcb','gerber','bom','cpl','out'):p.add_argument('--'+key,type=Path,required=True)
    run(p.parse_args())
