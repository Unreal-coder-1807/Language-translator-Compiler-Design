"""Diagnostics shared by the front end and CLI."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Diagnostic:
    code: str
    severity: str
    message: str
    line: int
    col: int

    def format(self) -> str:
        return f"line {self.line}, col {self.col}: {self.severity} {self.code}: {self.message}"


class MiniLangSyntaxError(Exception):
    diagnostic: Diagnostic

    def __init__(self, diagnostic: Diagnostic):
        self.diagnostic = diagnostic
        super().__init__(diagnostic.format())
