from typing import Iterable, Optional, Tuple
from .read import load_json
from .model import Report
from .match import parse_match, check_index, LayoutError
from . import events, phases

Source = Tuple[str, Iterable[bytes]]
def check_match(match: Source, events: Source, phases: Optional[Source] = None, index: Optional[Source] = None) -> Report:
    data=load_json(*match); index_data=load_json(*index) if index is not None else None
    report=Report()
    try: m=parse_match(data,report,match[0])
    except LayoutError as e:
        report.add(match[0],'-','layout','error',str(e)); return report
    if index is not None: check_index(index_data,m,report,index[0])
    from . import events as event_checks, phases as phase_checks
    event_checks.check(events[0],events[1],m,report)
    if phases is not None: phase_checks.check(phases[0],phases[1],m,report)
    return report
