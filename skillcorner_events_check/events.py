from typing import Dict, Iterable, Tuple

from . import rules as r
from .model import Report
from .table import read_table, check_times, check_side, match_id, frame_order

def check(file: str, lines: Iterable[bytes], m: Dict[str, object], report: Report) -> None:
    rows=read_table(file,lines,r.EVENT_COLUMNS,report)
    if rows is None: return
    seen={}; counts={t:0 for t in r.EVENT_TYPES}; missing={}; earlier=0; positions=0; outside=0; overs=[(0,None),(0,None)]
    good=[]
    for line,row in rows:
        good.append((line,row))
        match_id(report,file,line,row,m)
        ident=row['event_id']; typ=row['event_type']; counts[typ]+=1
        if ident in seen: report.add(file,line,'event-id-dup','error','event_id %s is also on line %d' % (r.show(ident),seen[ident][0]))
        else: seen[ident]=(line,row)
        start=int(row['frame_start']); end=int(row['frame_end']); p=int(row['period']); physical=row['frame_physical_start']
        frame_order(report,file,line,start,end)
        period=m['periods'][p-1] if p<=len(m['periods']) else None
        if period is None: report.add(file,line,'out-of-period','error','period %d is not in the match file' % p)
        else:
            for name in ('frame_start','frame_end','frame_physical_start'):
                value=row[name]
                if value and not period['start_frame']<=int(value)<=period['end_frame']:
                    report.add(file,line,'out-of-period','error','%s %s is outside period %d (frames %d to %d)' % (name,value,p,period['start_frame'],period['end_frame'])); break
        check_side(report,file,line,row,m,'team_id')
        player=int(row['player_id'])
        if player not in m['players']:
            if player not in missing: missing[player]=[line,0]
            missing[player][1]+=1
        error=False
        if typ=='on_ball_engagement':
            if not physical: msg='frame_physical_start is blank on an on_ball_engagement row'; error=True
            elif int(physical)>start: msg='frame_physical_start %s is above frame_start %d' % (physical,start); error=True
            elif int(physical)<start: earlier+=1
        elif physical: report.add(file,line,'physical-start','error','frame_physical_start %s is filled on a %s row; only on_ball_engagement rows have it' % (physical,typ))
        if error: report.add(file,line,'physical-start','error',msg)
        # A filled physical start on any other row is still an error, but
        # duration and time use frame_start. Skip those checks only when an
        # engagement's physical start cannot be trusted.
        if not error and period is not None and m['rate_ok']:
            name='frame_physical_start' if typ=='on_ball_engagement' else 'frame_start'
            check_times(report,file,line,row,period,name,int(row[name]),end)
        for x,y in (('x_start','y_start'),('x_end','y_end')):
            a=row[x]; b=row[y]
            if bool(a)!=bool(b): report.add(file,line,'position','error','%s is %s but %s is %s' % (x,r.show(a) if a else 'blank',y,r.show(b) if b else 'blank'))
            elif a and b:
                positions+=1; dx=abs(float(a))-m['length'] if abs(float(a)) > m['length'] else 0; dy=abs(float(b))-m['width'] if abs(float(b)) > m['width'] else 0
                if dx>0 or dy>0: outside+=1
                for i,d in enumerate((dx,dy)):
                    if d>overs[i][0]: overs[i]=(d,line)
    checked=0
    aid='associated_player_possession_event_id'; ast='associated_player_possession_frame_start'; aend='associated_player_possession_frame_end'
    for line,row in good:
        ident=row[aid]; typ=row['event_type']
        if not ident:
            if row[ast] or row[aend]: report.add(file,line,'assoc-frames','error','an associated possession frame is filled but associated_player_possession_event_id is blank')
            continue
        target=seen.get(ident)
        if target is None or target[1]['event_type']!='player_possession':
            desc='no row' if target is None else 'a %s row' % target[1]['event_type']
            report.add(file,line,'assoc-missing','error','associated_player_possession_event_id %s names %s, not a player_possession row' % (r.show(ident),desc)); continue
        checked+=1; targetline,tr=target; where='%s on line %d' % (r.show(ident),targetline)
        if row[ast]!=tr['frame_start']: report.add(file,line,'assoc-frames','error','%s %s is not frame_start %s of %s' % (ast,row[ast] or 'blank',tr['frame_start'],where))
        if typ=='on_ball_engagement':
            if row[aend]!=tr['frame_end']: report.add(file,line,'assoc-frames','error','%s %s is not frame_end %s of %s' % (aend,row[aend] or 'blank',tr['frame_end'],where))
        elif row[aend]: report.add(file,line,'assoc-frames','error','%s %s is filled on a %s row; only on_ball_engagement rows have it' % (aend,row[aend],typ))
    if not good: report.add(file,'-','layout','error','the file has no data rows')
    for player,(line,n) in missing.items(): report.add(file,line,'player-not-in-match','warning',"player_id %s is not in the match file's players list (%d rows, the first on this line)" % (player,n))
    report.add(file,'-','physical-earlier','info','%d of %d on_ball_engagement rows have frame_physical_start before frame_start; their duration and time_start are measured from frame_physical_start' % (earlier,counts['on_ball_engagement']))
    def over(item: Tuple[float, object]) -> str: return '%s m on line %d' % (r.num(item[0]),item[1]) if item[1] is not None else 'none'
    report.add(file,'-','outside','info','%d of %d start and end positions lie beyond half the pitch length %s or half the width %s; largest overshoot x %s, y %s' % (outside,positions,m['length_text'] or r.num(m['length']),m['width_text'] or r.num(m['width']),over(overs[0]),over(overs[1])))
    report.add(file,'-','events','info','%d event rows read (player_possession %d, off_ball_run %d, passing_option %d, on_ball_engagement %d); %d associated possessions checked' % (len(good),*(counts[t] for t in r.EVENT_TYPES),checked))
