"""
emit.py
=======
Unified Output Emitters for Valid Tags and Rejected Telemetry.
Supports NDJSON streaming, stdout, and memory buffers.
"""

import json
from typing import Optional, List, Dict, Any
from pathlib import Path
from .model import Tag

class TagEmitter:
    def __init__(self, output_file: Optional[Path] = None, log_stdout: bool = False):
        self.output_file = output_file
        self.log_stdout = log_stdout
        self.emitted_count = 0
        self.buffer: List[Dict[str, Any]] = []

        if self.output_file:
            self.output_file.parent.mkdir(parents=True, exist_ok=True)
            self._file_handle = open(self.output_file, "a", encoding="utf-8")
        else:
            self._file_handle = None

    def emit(self, tag: Tag):
        d = tag.to_dict()
        self.emitted_count += 1
        self.buffer.append(d)

        line = json.dumps(d)
        if self._file_handle:
            self._file_handle.write(line + "\n")
            self._file_handle.flush()

        if self.log_stdout:
            print(f"[EMIT TAG] {tag.device_id}.{tag.metric} = {tag.value} {tag.unit or ''} ({tag.ts})")

    def close(self):
        if self._file_handle:
            self._file_handle.close()
            self._file_handle = None

class RejectEmitter:
    def __init__(self, rejects_file: Optional[Path] = None, log_stdout: bool = False):
        self.rejects_file = rejects_file
        self.log_stdout = log_stdout
        self.rejected_count = 0
        self.buffer: List[Dict[str, Any]] = []

        if self.rejects_file:
            self.rejects_file.parent.mkdir(parents=True, exist_ok=True)
            self._file_handle = open(self.rejects_file, "a", encoding="utf-8")
        else:
            self._file_handle = None

    def emit_reject(self, proto: str, reason: str, payload: Any, identifier: str = ""):
        self.rejected_count += 1
        record = {
            "proto": proto,
            "reason": reason,
            "identifier": identifier,
            "payload": payload
        }
        self.buffer.append(record)

        line = json.dumps(record)
        if self._file_handle:
            self._file_handle.write(line + "\n")
            self._file_handle.flush()

        if self.log_stdout:
            print(f"[REJECT] {proto} ({reason}): {identifier}")

    def close(self):
        if self._file_handle:
            self._file_handle.close()
            self._file_handle = None
