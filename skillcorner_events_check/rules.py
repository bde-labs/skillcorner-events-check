import json
FRAME = r'0|[1-9][0-9]{0,8}'
ID = r'[1-9][0-9]{0,9}'
EVENT_ID = r'(?:0|[1-9][0-9]{0,8})_(?:0|[1-9][0-9]{0,8})'
TIME = r'([0-9]{2,3}):([0-5][0-9])\.([0-9])'
DURATION = r'(0|[1-9][0-9]{0,5})\.([0-9])'
SIDE = r'left_to_right|right_to_left'
COORD = r'-?(?:0|[1-9][0-9]{0,2})(?:\.[0-9]{1,4})?'
INDEX = FRAME
EVENT_TYPES = ('player_possession', 'off_ball_run', 'passing_option', 'on_ball_engagement')
SIDES = ('left_to_right', 'right_to_left')
PERIOD2_START_TENTHS = 27000
RATE_TOLERANCE = 0.006
EVENT_COLUMNS = ('event_id','match_id','frame_start','frame_end','frame_physical_start','time_start','time_end','duration','period','attacking_side','event_type','player_id','team_id','x_start','y_start','x_end','y_end','associated_player_possession_event_id','associated_player_possession_frame_start','associated_player_possession_frame_end')
PHASE_COLUMNS = ('index','match_id','frame_start','frame_end','time_start','time_end','duration','period','team_in_possession_id','attacking_side')
def show(cell: str) -> str: return json.dumps(cell[:40])
def tenths_of_time(s: str) -> int:
    m, rest = s.split(':'); sec, d = rest.split('.')
    return int(m)*600+int(sec)*10+int(d)
def tenths_of_duration(s: str) -> int:
    a,b=s.split('.'); return int(a)*10+int(b)
def clock(t: int) -> str: return '%02d:%02d.%d' % (t//600,(t//10)%60,t%10)
def seconds(t: int) -> str: return '%d.%d' % (t//10,t%10)
def num(x: float) -> str:
    s=('%.2f' % x).rstrip('0').rstrip('.')
    return '0' if s in ('', '-0') else s
