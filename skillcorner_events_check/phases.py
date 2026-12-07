from typing import Dict, Iterable

from .model import Report
from .rules import PHASE_COLUMNS
from .table import read_table, check_times, check_side, match_id, frame_order

def check(file: str, lines: Iterable[bytes], m: Dict[str, object], report: Report) -> None:
    rows=read_table(file,lines,PHASE_COLUMNS,report)
    if rows is None: return
    previous=None; outside=0; count=0
    for line,row in rows:
        count+=1
        match_id(report,file,line,row,m)
        index=int(row['index']); expected=0 if previous is None else previous[1]+1
        if index!=expected: report.add(file,line,'phase-index','error','index %d; expected %d' % (index,expected))
        start=int(row['frame_start']); end=int(row['frame_end']); p=int(row['period'])
        frame_order(report,file,line,start,end)
        if previous is not None and start<previous[2]: report.add(file,line,'phase-overlap','error','frame_start %d is before frame_end %d of the phase on line %d' % (start,previous[2],previous[0]))
        if p>len(m['periods']): report.add(file,line,'out-of-period','error','period %d is not in the match file' % p)
        else:
            period=m['periods'][p-1]; ps=period['start_frame']; pe=period['end_frame']
            if start<ps or end>pe:
                outside+=1; report.add(file,line,'phase-out-of-period','warning','frames %d to %d are not inside period %d (frames %d to %d)' % (start,end,p,ps,pe))
            if m['rate_ok']: check_times(report,file,line,row,period,'frame_start',start,end)
        check_side(report,file,line,row,m,'team_in_possession_id')
        previous=(line,index,end)
    if not count: report.add(file,'-','layout','error','the file has no data rows')
    report.add(file,'-','phases','info','%d phase rows read; %d not inside their period' % (count,outside))
