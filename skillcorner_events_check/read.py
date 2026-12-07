import json
from typing import Any, Iterable, Iterator, List, Tuple

class InputError(Exception):
    def __init__(self, file: str, message: str) -> None:
        self.file, self.message = file, message
        super().__init__(message)

def rows(file: str, lines: Iterable[bytes]) -> Iterator[Tuple[int, List[str]]]:
    try:
        for n, line in enumerate(lines, 1):
            if line.endswith(b'\n'): line = line[:-1]
            if line.endswith(b'\r'): line = line[:-1]
            try: text = line.decode('utf-8')
            except UnicodeDecodeError: raise InputError(file, 'line %d is not UTF-8' % n)
            yield n, text.split(',')
    except OSError:
        raise InputError(file, 'cannot read the file')

def load_json(file: str, lines: Iterable[bytes]) -> Any:
    try: data = b''.join(lines)
    except OSError: raise InputError(file, 'cannot read the file')
    try: text = data.decode('utf-8')
    except UnicodeDecodeError: raise InputError(file, 'the file is not UTF-8')
    def bad(value: object) -> None: raise ValueError(value)
    def finite(value: str) -> float:
        result = float(value)
        if result == float('inf') or result == -float('inf') or result != result: raise ValueError(value)
        return result
    try: return json.loads(text, parse_constant=bad, parse_float=finite)
    except (ValueError, RecursionError): raise InputError(file, 'the file is not valid JSON')
