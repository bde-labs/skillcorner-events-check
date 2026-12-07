import json
from typing import Any, BinaryIO, Callable, Dict, TextIO

from .checks import check_match
from .model import Report
from .read import InputError

USAGE = 'usage: python3 -B -m skillcorner_events_check [--json] --match MATCH.json --events EVENTS.csv [--phases PHASES.csv] [--index MATCHES.json]'
FOOTER = "not checked: whether the files are right about the match; how well anyone played; tracking data; scores, subtypes and other columns; player names. SkillCorner's files and documentation win."
def open_file(path: str) -> BinaryIO:
    try: return open(path,'rb')
    except OSError: raise InputError(path,'cannot read the file')
def render(report: Report) -> str:
    result=['%s %s %s %s: %s' % (f.file,f.line,f.check_id,f.severity,f.message) for f in report.findings]
    result += ['%s - %s %s: %d more not shown' % (file,check,severity,count) for (file,check,severity),count in report.not_shown.items()]
    result += ['result errors=%d warnings=%d infos=%d' % (report.counts['error'],report.counts['warning'],report.counts['info']),FOOTER]
    return '\n'.join(result)+'\n'
def to_json(files: Dict[str, str], report: Report) -> Dict[str, Any]:
    return {'files':{name:files.get('--'+name) for name in ('match','events','phases','index')},'findings':[{'file':f.file,'line':f.line,'check':f.check_id,'severity':f.severity,'message':f.message} for f in report.findings], 'not_shown':[{'file':file,'check':check,'severity':severity,'count':count} for (file,check,severity),count in report.not_shown.items()], 'errors':report.counts['error'],'warnings':report.counts['warning'],'infos':report.counts['info'],'not_checked':FOOTER}
def main(argv: list, stdout: TextIO, stderr: TextIO, opener: Callable[[str], BinaryIO] = open_file) -> int:
    files={}; json_output=False; i=0; problem=None
    while i<len(argv):
        arg=argv[i]
        if arg=='--json':
            if json_output: problem='--json given twice'; break
            json_output=True; i+=1
        elif arg in ('--match','--events','--phases','--index'):
            if arg in files: problem=arg+' given twice'; break
            if i+1==len(argv): problem=arg+' needs a file name'; break
            files[arg]=argv[i+1]; i+=2
        else: problem='unexpected argument '+arg; break
    if problem is None:
        for name in ('--match','--events'):
            if name not in files: problem=name+' is required'; break
    if problem:
        stderr.write('error: %s\n%s\n' % (problem,USAGE)); return 2
    opened=[]
    try:
        sources={}
        for name in ('--match','--events','--phases','--index'):
            if name in files:
                f=opener(files[name]); opened.append(f); sources[name]=(files[name],f)
        report=check_match(sources['--match'],sources['--events'],sources.get('--phases'),sources.get('--index'))
    except InputError as e:
        stderr.write('%s: input error: %s\n' % (e.file,e.message)); return 2
    finally:
        for f in opened: f.close()
    stdout.write(json.dumps(to_json(files,report),indent=2)+'\n' if json_output else render(report))
    return 1 if report.has_error else 0
