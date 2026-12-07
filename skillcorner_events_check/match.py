import json
from typing import Optional

from .rules import SIDES, RATE_TOLERANCE

class LayoutError(Exception): pass

def field(data: object, path: str, kind: str) -> object:
    value = data
    parts = path.split('.')
    for i, key in enumerate(parts):
        if not isinstance(value, dict) or key not in value: raise LayoutError('key %s is missing' % '.'.join(parts[:i+1]))
        value = value[key]
    if kind == 'id' and (type(value) is not int or value < 1): raise LayoutError('key %s is not a whole number above 0' % path)
    if kind == 'str' and not isinstance(value, str): raise LayoutError('key %s is not a string' % path)
    return value

def parse_match(data: object, report: object, file: str) -> dict:
    if not isinstance(data, dict): raise LayoutError('the file is not a JSON object')
    mid=field(data,'id','id'); home=field(data,'home_team.id','id'); away=field(data,'away_team.id','id'); date=field(data,'date_time','str')
    if 'match_periods' not in data: raise LayoutError('key match_periods is missing')
    periods=data['match_periods']
    if not isinstance(periods,list) or len(periods) not in (1,2) or any(not isinstance(p,dict) or type(p.get('period')) is not int or p['period'] != i+1 for i,p in enumerate(periods)):
        raise LayoutError('key match_periods must list period 1, or periods 1 and 2, in order')
    for i,p in enumerate(periods):
        for name in ('start_frame','end_frame','duration_frames'):
            if type(p.get(name)) is not int or p[name] < 0: raise LayoutError('key match_periods[%d].%s is not a whole number of at least 0' % (i,name))
        if type(p.get('duration_minutes')) not in (int,float): raise LayoutError('key match_periods[%d].duration_minutes is not a number' % i)
    if 'home_team_side' not in data: raise LayoutError('key home_team_side is missing')
    sides=data['home_team_side']
    if not isinstance(sides,list) or len(sides)!=len(periods) or any(s not in SIDES for s in sides): raise LayoutError('key home_team_side must hold left_to_right or right_to_left once per period')
    if 'players' not in data: raise LayoutError('key players is missing')
    if not isinstance(data['players'],list): raise LayoutError('key players is not a list')
    players=set()
    for i,p in enumerate(data['players']):
        if not isinstance(p,dict) or 'id' not in p: raise LayoutError('key players[%d].id is missing' % i)
        if type(p['id']) is not int or p['id']<1: raise LayoutError('key players[%d].id is not a whole number above 0' % i)
        players.add(p['id'])
    for name in ('pitch_length','pitch_width'):
        if name not in data: raise LayoutError('key %s is missing' % name)
        if type(data[name]) not in (int,float) or data[name]<=0: raise LayoutError('key %s is not a number above 0' % name)
    rate_ok=True
    for p in periods:
        n=p['period']; s=p['start_frame']; e=p['end_frame']; d=p['duration_frames']; m=p['duration_minutes']
        if e<s: report.add(file,'-','period','error','period %s: end_frame %s is below start_frame %s' % (n,e,s))
        elif d != e-s: report.add(file,'-','period','error','period %s: duration_frames %s is not end_frame %s - start_frame %s = %s' % (n,d,e,s,e-s))
        try:
            expected = d / 600
            bad_rate = abs(m - expected) > RATE_TOLERANCE
            expected_text = '%.3f' % expected
        except OverflowError:
            numerator, denominator = m.as_integer_ratio() if isinstance(m, float) else (m, 1)
            bad_rate = abs(numerator * 600 - d * denominator) * 1000 > 6 * 600 * denominator
            thousandths, remainder = divmod(d * 1000, 600)
            if remainder * 2 > 600 or (remainder * 2 == 600 and thousandths % 2):
                thousandths += 1
            expected_text = '%d.%03d' % divmod(thousandths, 1000)
        if bad_rate:
            rate_ok=False
            report.add(file,'-','rate','error','period %s: duration_minutes %s is not duration_frames %s / 600 = %s; duration and time are not checked' % (n,m,d,expected_text))
    if rate_ok: report.add(file,'-','rate','info','10 frames per second: duration_minutes equals duration_frames / 600 to within 0.006 in %d of %d periods' % (len(periods),len(periods)))
    def half(value: float) -> float:
        try:
            return value / 2
        except OverflowError:
            return value // 2
    def half_text(value: float) -> Optional[str]:
        if type(value) is int and type(half(value)) is int:
            return str(value // 2) + ('.5' if value % 2 else '')
        return None
    return {'id':mid,'home':home,'away':away,'date':date,'periods':periods,'sides':sides,'players':players,'length':half(data['pitch_length']),'width':half(data['pitch_width']),'length_text':half_text(data['pitch_length']),'width_text':half_text(data['pitch_width']),'rate_ok':rate_ok}

def check_index(data: object, m: dict, report: object, file: str) -> None:
    if not isinstance(data,list): report.add(file,'-','layout','error','the file is not a JSON list'); return
    found=None
    for i,entry in enumerate(data):
        try:
            ident=field(entry,'id','id')
            if ident==m['id'] and found is None:
                found=[field(entry,'home_team.id','id'),field(entry,'away_team.id','id'),field(entry,'date_time','str')]
        except LayoutError as e:
            report.add(file,'-','layout','error','entry %d: %s' % (i,e)); return
    if found is None: report.add(file,'-','index-mismatch','error','match %s is not in the index (%d entries)' % (m['id'],len(data))); return
    for name,a,b in zip(('home_team.id','away_team.id','date_time'),(m['home'],m['away'],m['date']),found):
        if a!=b:
            report.add(file,'-','index-mismatch','error','%s is %s in the match file and %s in the index' % (name,json.dumps(a),json.dumps(b)))
