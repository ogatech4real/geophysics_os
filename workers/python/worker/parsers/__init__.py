"""Parser modules for geophysical data formats."""

from .file_profiler import profile_file, detect_file_format, detect_geophysical_method
from .registry import get_registry, parse_with_registry, register_parser
from .excel_parser import parse_excel, ExcelParseError
from .ert_csv import parse_ert_csv, ERTParseError
from .ai_detector import detect_with_ai  # Optional - requires OPENAI_API_KEY

__all__ = [
    "profile_file",
    "detect_file_format",
    "detect_geophysical_method",
    "get_registry",
    "parse_with_registry",
    "register_parser",
    "parse_excel",
    "ExcelParseError",
    "parse_ert_csv",
    "ERTParseError",
    "detect_with_ai",
]
