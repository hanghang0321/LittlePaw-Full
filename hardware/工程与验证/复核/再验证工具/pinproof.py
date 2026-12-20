"""Independent KiCad schematic XML to native pad and fabrication network proof."""
from source_io import *
import xml.etree.ElementTree as xml
from collections import defaultdict

def compare_xml(h,path,chips,pads):
    tree=xml.parse(path).getroot()
    locs=tree.findall('components/comp')
    components={n.get('ref'):n for n in locs}
    assert len(locs)==len(components)
    if components.keys()!=chips.keys():
        issue(h,'symbols and footprints differ',sorted(set(components)^set(chips)))
    checked=0
    for r,z in components.items():
        if r not in chips:continue
        c=chips[r]
        if z.findtext('footprint')!=c['fp']or z.findtext('value')!=c['props']['Value']:
            issue(h,'symbol-to-footprint kind or value',[r,z.findtext('footprint'),c['fp'],z.findtext('value'),c['props']['Value']])
        if (z.find('property[@name="dnp"]')is not None)!=('dnp'in c['attr']):issue(h,'DNP mismatch',r)
        checked+=1
    expect={};actual={};instances=defaultdict(list)
    for net in tree.findall('nets/net'):
        name=net.get('name');assert name
        for z in net.findall('node'):
            pair=(z.get('ref'),z.get('pin'))
            assert pair not in expect or expect[pair]==name,(pair,name)
            expect[pair]=name
    for p in pads:
        if p['kind']=='np_thru_hole':continue
        pair=p['ref'],p['pin']
        if pair in actual and actual[pair]!=p['net']:issue(h,'multiple nets for one pad number',[pair,actual[pair],p['net']])
        actual[pair]=p['net'];instances[pair].append(p)
    conflicts=[(r,p,expect.get((r,p)),actual.get((r,p))) for r,p in sorted(set(expect)|set(actual)) if expect.get((r,p))!=actual.get((r,p))]
    if conflicts:issue(h,'schematic-to-pcb net mismatch',conflicts)
    h['schematic_map']={'sha256':sha(path.read_bytes()),'symbols_checked':checked,
         'electrical_pads':sum(len(v)for v in instances.values()),'distinct_pin_numbers':len(actual),
         'nets':len(set(actual.values())),'conflicts':len(conflicts),'pin_numbers_with_multiple_lands':sum(1 for v in instances.values()if len(v)>1)}
    with (core.BASE/'pinmap.csv').open('w',encoding='utf-8-sig',newline='')as fh:
        out=csv.writer(fh);out.writerow(['symbol','pin','schematic_net','PCB_net','pad_type','layer','X_frame_mm','Y_frame_mm','X_KiCad_mm','Y_KiCad_mm','paste_assigned_in_pad'])
        for pair in sorted(instances):
            for p in instances[pair]:
                x,y=p['p']
                out.writerow([*pair,expect.get(pair,''),p['net'],p['kind'],names[p['i']]if p['kind']=='smd'else'Through',x,y,round(x+60,6),round(140-y,6),'Paste'in p['layers']])
    return actual
def fab_reports(h,pcb,pads=None):
    base=pcb.parent.parent
    out={}
    for name in ('refill','drc','erc'):
        p=base/(name+'.json')
        if not p.is_file():continue
        d=json.loads(p.read_text('utf-8-sig'))
        n=len(d.get('violations',[]))+sum(len(q.get('violations',[]))for q in d.get('sheets',[]))
        report={'sha256':sha(p.read_bytes()),'source':d.get('source'),'tool':d.get('kicad_version'),'date':d.get('date'),
            'violations':n,'unconnected':len(d.get('unconnected_items',[])),'parity':len(d.get('schematic_parity',[])),
            'ignored':[z.get('key')for z in d.get('ignored_checks',[])]}
        # This release must have zero violations, including ERC warnings.
        if n or report['unconnected']or report['parity']:
            issue(h,name+' stored report',report)
        out[name]=report
    if out:h['optional_stored_reports']=out
def selected(h,path,bom,chips):
    d=json.loads(path.read_text(encoding='utf-8-sig'));src=d['mapping']
    manual={}
    for r,m in src.items():
        assert len(m)==3
        if r in chips and chips[r]['active']:
            q=bom.get(r)
            if not q or [q[0],q[2],q[3]]!=m:issue(h,'native selection -> placement BOM',[r,q,m])
        elif r in chips and 'through_hole'in chips[r]['attr']and 'dnp'not in chips[r]['attr']:manual[r]=m
        else:issue(h,'inactive selected part',[r,m])
    omitted=[r for r,c in chips.items()if c['active']and r not in src]
    if omitted:issue(h,'missing from part selection',omitted)
    h['selected_catalog']={'sha256':sha(path.read_bytes()),'num_choices':len(src),'through_hole_omitted_from_SMT':manual}
