from dataclasses import dataclass
from typing import Dict, List, Tuple

MAX_SHOWN = 10

@dataclass(frozen=True)
class Finding:
    file: str
    line: str
    check_id: str
    severity: str
    message: str

class Report:
    def __init__(self) -> None:
        self.findings: List[Finding] = []
        self.not_shown: Dict[Tuple[str, str, str], int] = {}
        self.counts: Dict[str, int] = {'error': 0, 'warning': 0, 'info': 0}
    def add(self, file: str, line: object, check_id: str, severity: str, message: str) -> None:
        self.counts[severity] += 1
        if sum(f.file == file and f.check_id == check_id for f in self.findings) < MAX_SHOWN:
            self.findings.append(Finding(file, str(line), check_id, severity, message))
        else:
            key = (file, check_id, severity)
            self.not_shown[key] = self.not_shown.get(key, 0) + 1
    @property
    def has_error(self) -> bool:
        return self.counts['error'] > 0
