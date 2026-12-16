import json
import re
import subprocess
import sys

from generate.chart import CHART, source

FIXTURE = CHART.parent / "spec" / "shell" / "chart-data.json"

NERD = {
    "fedora": "",
    "tux": "",
    "clock": "\U000f0150",
    "box": "\U000f03d7",
    "kde": "",
    "display": "\U000f0379",
    "cpu": "\U000f061a",
    "gpu": "\U000f08ae",
    "ram": "\U000f035b",
    "disk": "\U000f02ca",
    "console": "\U000f018d",
    "term": "\U000f07b7",
    "cube": "\U000f01a7",
    "vpn": "\U000f0565",
    "branch": "",
    "tf": "",
    "helm": "\U000f10fe",
}

CONSTRUCTORS = "T|SP|IC|IC2|DOT|CHIP|BAR|BX|HL|HB|SW|CUR|ROW|P|WIN|fetchWin"

CELL_MODEL = r"""
const $cell=(ch,fg=null,bg=null,bold=false)=>[ch,fg,bg,bold];
const $part=list=>({n:list.length,c:list});
const $flat=parts=>parts.flatMap(p=>p.c);
const $spaces=n=>Array.from({length:Math.max(0,n)},()=>$cell(' '));
const $text=row=>row.map(x=>x[0]).join('');
const $WIN=WIN;
const $log={rows:[],prompts:[],windows:[]};
T=(t,c,cls='')=>$part([...t].map(ch=>$cell(ch,c,null,cls==='ff-b')));
SP=n=>$part($spaces(n));
IC=(k,c)=>$part([$cell('{icon:'+k+'}',c)]);
IC2=(k,c)=>$part([$cell('{icon:'+k+'}',c),$cell(' ')]);
DOT=c=>$part([$cell('{dot}',c)]);
CHIP=(parts,bg=C.ash)=>$part([$cell('{cap-left}',bg),...parts.flatMap(p=>p.c.map(x=>[x[0],x[1],bg,x[3]])),$cell('{cap-right}',bg)]);
BAR=(p,w,hot)=>{const f=Math.round(p/100*w);return $part([...Array(f).fill(0).map(()=>$cell('━',hot?C.art:C.fog)),...Array(w-f).fill(0).map(()=>$cell('─',C.seam))]);};
BX=(ch,c=FR)=>$part([$cell(ch,c)]);
HL=(n,c=FR)=>$part(Array.from({length:n},()=>$cell('─',c)));
HB=(top,bot)=>$part([$cell('▀',top,bot)]);
SW=(top,bot)=>$part([0,1,2].map(()=>$cell('▀',top,bot)));
CUR=$part([$cell('{cursor}',C.art)]);
const $row=(L,R,cols)=>[...$flat(L),...$spaces(R.length?Math.max(1,cols-cells(L)-cells(R)):0),...$flat(R)];
ROW=(L,R=[],cols=0)=>{$log.rows.push({L,R,cols});return $row(L,R,cols);};
P=(o,cols)=>{const p=prompt({...o,cmd:[]});const typed=$flat(o.cmd||[]);
  $log.prompts.push({cols,left:$flat(p.L),right:$flat(p.R),cmd:$text(typed)});
  return $row([...p.L,...(o.cmd||[])],p.R,cols);};
WIN=(...args)=>{const html=$WIN(...args);const tab=/class="on">([^<]*)</.exec(args[4]);
  $log.windows.push({tab:tab?tab[1]:'',title:/<span class="tt">([^<]*)</.exec(html)[1]});return html;};
fetchWin=()=>'';

const $run=name=>{$log.rows=[];$log.prompts=[];M[name]();return $log;};
const out={};
out.anatomy=$run('anatomy').rows.map(e=>({cols:e.cols,left:$flat(e.L),right:$flat(e.R)}));
out.session=$run('session').prompts;
out.newtab={rows:panelRows(STATE.calm).map($flat),prompt:$run('newtab').prompts[0]};
out.compact=$run('split').rows.slice(0,9).map(e=>$flat(e.L.slice(1)));
out.text=panelRows(STATE.calm,'terminal').map($flat);
out.groups=Object.fromEntries(Object.entries(groups(STATE.calm)).map(([k,rows])=>[k,rows.map(r=>[r[0],r[1]])]));
out.marks={full:MK.full,small:MK.small,braille:MK.braille,braille_small:MK.braille_small};
$log.windows=[];
Object.keys(M).forEach($run);
out.tabs_and_titles=$log.windows;
console.log(JSON.stringify(out));
"""


def chart_script() -> str:
    text = source("terminal.html")
    body = text[text.index("const MK="):text.index("/* calm vs alert */")]
    return re.sub(rf"^const ({CONSTRUCTORS})=", r"var \1=", body, flags=re.M) + CELL_MODEL


def chart_data() -> dict:
    run = subprocess.run(["node", "-"], input=chart_script(), capture_output=True, text=True, check=True)
    return json.loads(run.stdout)


def levels(value) -> int:
    if isinstance(value, dict):
        return 99
    if isinstance(value, list):
        return 1 + max(map(levels, value), default=0)
    return 0


def dump(value, indent="") -> str:
    if isinstance(value, dict):
        inner = indent + "  "
        items = [f"{inner}{json.dumps(key, ensure_ascii=False)}: {dump(value[key], inner)}" for key in sorted(value)]
        return "{\n" + ",\n".join(items) + f"\n{indent}}}" if items else "{}"
    if isinstance(value, list) and value and levels(value) > 2:
        inner = indent + "  "
        return "[\n" + ",\n".join(inner + dump(item, inner) for item in value) + f"\n{indent}]"
    return json.dumps(value, ensure_ascii=False)


def main():
    if "--write" not in sys.argv:
        sys.exit("usage: python3 -m generate.shellchart --write")
    FIXTURE.parent.mkdir(parents=True, exist_ok=True)
    FIXTURE.write_text(dump(chart_data()) + "\n")


if __name__ == "__main__":
    main()
