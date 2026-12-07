import re
from typing import Dict, Iterable, Iterator, Optional, Sequence, Tuple

from . import rules as r
from .model import Report
from .read import rows

KINDS = {
 'event_id': (r.EVENT_ID,'an event id such as 8_0',False), 'index':(r.INDEX,'a whole number of at least 0',False),
 'match_id':(r.ID,'a whole number above 0',False), 'player_id':(r.ID,'a whole number above 0',False), 'team_id':(r.ID,'a whole number above 0',False), 'team_in_possession_id':(r.ID,'a whole number above 0',False),
 'frame_start':(r.FRAME,'a frame number',False), 'frame_end':(r.FRAME,'a frame number',False), 'frame_physical_start':(r.FRAME,'a frame number or blank',True),
 'time_start':(r.TIME,'a time MM:SS.d',False), 'time_end':(r.TIME,'a time MM:SS.d',False), 'duration':(r.DURATION,'a duration in seconds with one decimal',False), 'period':('1|2','period 1 or 2',False), 'attacking_side':(r.SIDE,'left_to_right or right_to_left',False), 'event_type':('|'.join(r.EVENT_TYPES),'player_possession, off_ball_run, passing_option or on_ball_engagement',False),
 'associated_player_possession_event_id':(r.EVENT_ID,'an event id or blank',True)}
for name in ('x_start','y_start','x_end','y_end'): KINDS[name]=(r.COORD,'a coordinate in metres or blank',True)
for name in ('associated_player_possession_frame_start','associated_player_possession_frame_end'): KINDS[name]=(r.FRAME,'a frame number or blank',True)

def read_table(file: str, lines: Iterable[bytes], columns: Sequence[str], report: Report) -> Optional[Iterator[Tuple[int, Dict[str, str]]]]:
    iterator=iter(rows(file,lines)); header=next(iterator,None)
    if header is None: report.add(file,'-','layout','error','the file is empty'); return None
    cells=header[1]
    header_bad=False
    for name in columns:
        count=cells.count(name)
        if count!=1:
            header_bad=True
            msg='line 1 has no column %s' % name if count==0 else 'line 1 has column %s %d times; expected once' % (name,count)
            report.add(file,'1','layout','error',msg)
    if header_bad:
        # Still consume input to detect UTF-8 and read errors. Row checks wait
        # until every required header column is present once.
        for _ in iterator: pass
        return None
    def valid_rows() -> Iterator[Tuple[int, Dict[str, str]]]:
        for line,values in iterator:
            if len(values)!=len(cells): report.add(file,line,'layout','error','%d cells; expected %d' % (len(values),len(cells))); continue
            row={name: values[cells.index(name)] for name in columns}
            for name in columns:
                value=row[name]; pattern,words,blank=KINDS[name]
                if not (blank and value=='') and not re.fullmatch(pattern,value):
                    report.add(file,line,'layout','error','column %s: %s is not %s' % (name,r.show(value),words)); break
            else: yield line,row
    return valid_rows()

def check_times(report: Report, file: str, line: int, row: Dict[str, str], period: Dict[str, int], start_name: str, start: int, end: int) -> None:
    if end>=start and r.tenths_of_duration(row['duration'])!=end-start:
        report.add(file,line,'duration','error','duration %s is not (frame_end %d - %s %d) / 10 = %s' % (row['duration'],end,start_name,start,r.seconds(end-start)))
    p=int(row['period']); base=0 if p==1 else r.PERIOD2_START_TENTHS; ps=period['start_frame']
    for col,name,frame in (('time_start',start_name,start),('time_end','frame_end',end)):
        if frame<ps: continue
        expected=base+frame-ps
        if r.tenths_of_time(row[col])!=expected:
            report.add(file,line,'time','error','%s %s is not %s + (%s %d - period %d start_frame %d) / 10 = %s' % (col,row[col],r.clock(base),name,frame,p,ps,r.clock(expected)))

def check_side(report: Report, file: str, line: int, row: Dict[str, str], m: Dict[str, object], team_col: str) -> None:
    team=int(row[team_col]); p=int(row['period'])
    if team not in (m['home'],m['away']): report.add(file,line,'team','error','%s %d is neither the home team %d nor the away team %d' % (team_col,team,m['home'],m['away'])); return
    if p>len(m['periods']): return
    side=m['sides'][p-1]
    # Home wins when both ids are equal. Away is the other side only then.
    if team!=m['home'] and team==m['away']: side=r.SIDES[1] if side==r.SIDES[0] else r.SIDES[0]
    if row['attacking_side']!=side: report.add(file,line,'side','error','attacking_side %s but home_team_side gives %s for team %d in period %d' % (row['attacking_side'],side,team,p))

def match_id(report: Report, file: str, line: int, row: Dict[str, str], m: Dict[str, object]) -> None:
    if int(row['match_id'])!=m['id']: report.add(file,line,'match-id','error',"match_id %s is not the match file's id %s" % (row['match_id'],m['id']))

def frame_order(report: Report, file: str, line: int, start: int, end: int) -> None:
    if end<start: report.add(file,line,'frame-order','error','frame_end %d is below frame_start %d' % (end,start))
