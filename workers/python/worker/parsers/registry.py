"""
Parser registry for geophysical data formats.

Capability-based parser registration and routing.
"""

from typing import Dict, Any, Callable, Optional, List, Tuple
from .ert_csv import parse_ert_csv, ERTParseError
from .excel_parser import parse_excel, ExcelParseError


class ParserRegistry:
    """Registry for format/method parsers."""
    
    def __init__(self):
        """Initialize registry with default parsers."""
        self._parsers: Dict[Tuple[str, str], Callable] = {}
        self._register_defaults()
    
    def _register_defaults(self):
        """Register default parsers."""
        # CSV parsers
        self.register("csv", "ert", self._parse_csv_ert)
        self.register("csv", "ert_ip", self._parse_csv_ert)
        self.register("csv", "unknown", self._parse_csv_ert)  # Fallback
        
        # Excel parsers
        self.register("excel_xlsx", "ert", self._parse_excel_ert)
        self.register("excel_xlsx", "ert_ip", self._parse_excel_ert)
        self.register("excel_xlsx", "unknown", self._parse_excel_ert)
        self.register("excel_xls", "ert", self._parse_excel_ert)
        self.register("excel_xls", "ert_ip", self._parse_excel_ert)
        self.register("excel_xls", "unknown", self._parse_excel_ert)
    
    def register(self, format_type: str, method: str, parser: Callable) -> None:
        """Register a parser for format/method combination.
        
        Args:
            format_type: File format (csv, excel_xlsx, excel_xls, json, etc.)
            method: Geophysical method (ert, ert_ip, seismic, etc.)
            parser: Parser function that takes (content: bytes, **kwargs) -> Dict[str, Any]
        """
        key = (format_type, method)
        self._parsers[key] = parser
    
    def get_parser(self, format_type: str, method: str) -> Optional[Callable]:
        """Get parser for format/method combination.
        
        Args:
            format_type: File format
            method: Geophysical method
            
        Returns:
            Parser function or None if not found
        """
        # Try exact match
        key = (format_type, method)
        if key in self._parsers:
            return self._parsers[key]
        
        # Try with "unknown" method (fallback)
        key_unknown = (format_type, "unknown")
        if key_unknown in self._parsers:
            return self._parsers[key_unknown]
        
        # Try with "csv" format if format is generic
        if format_type in ["text", "generic"]:
            key_csv = ("csv", method)
            if key_csv in self._parsers:
                return self._parsers[key_csv]
            key_csv_unknown = ("csv", "unknown")
            if key_csv_unknown in self._parsers:
                return self._parsers[key_csv_unknown]
        
        return None
    
    def parse(self, content: bytes, format_type: str, method: str, **kwargs) -> Dict[str, Any]:
        """Parse content using registered parser.
        
        Args:
            content: File content as bytes
            format_type: Detected file format
            method: Detected geophysical method
            **kwargs: Additional parser arguments
            
        Returns:
            Parsed data structure
            
        Raises:
            ValueError: If no parser found
            Exception: If parsing fails
        """
        parser = self.get_parser(format_type, method)
        
        if not parser:
            raise ValueError(
                f"No parser registered for format={format_type}, method={method}. "
                f"Available parsers: {list(self._parsers.keys())}"
            )
        
        return parser(content, **kwargs)
    
    def list_parsers(self) -> List[Tuple[str, str]]:
        """List all registered parsers.
        
        Returns:
            List of (format_type, method) tuples
        """
        return list(self._parsers.keys())
    
    # Parser implementations
    
    def _parse_csv_ert(self, content: bytes, **kwargs) -> Dict[str, Any]:
        """Parse CSV as ERT data."""
        format_type = kwargs.get("format_type", "auto")
        return parse_ert_csv(content, format_type=format_type)
    
    def _parse_excel_ert(self, content: bytes, **kwargs) -> Dict[str, Any]:
        """Parse Excel as ERT data."""
        sheet_name = kwargs.get("sheet_name")
        return parse_excel(content, sheet_name=sheet_name)


# Global registry instance
_registry: Optional[ParserRegistry] = None


def get_registry() -> ParserRegistry:
    """Get global parser registry instance.
    
    Returns:
        ParserRegistry instance
    """
    global _registry
    if _registry is None:
        _registry = ParserRegistry()
    return _registry


def register_parser(format_type: str, method: str, parser: Callable) -> None:
    """Register a parser in the global registry.
    
    Args:
        format_type: File format
        method: Geophysical method
        parser: Parser function
    """
    get_registry().register(format_type, method, parser)


def parse_with_registry(content: bytes, format_type: str, method: str, **kwargs) -> Dict[str, Any]:
    """Parse content using global registry.
    
    Args:
        content: File content as bytes
        format_type: Detected file format
        method: Detected geophysical method
        **kwargs: Additional parser arguments
        
    Returns:
        Parsed data structure
    """
    return get_registry().parse(content, format_type, method, **kwargs)
