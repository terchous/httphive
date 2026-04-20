import re
from dataclasses import dataclass, field
from typing import Protocol

ANSI_PATTERN = re.compile(r"\x1b\[[0-9;]*m")


@dataclass
class ParsedResult:
    url: str
    status_code: int | None = None
    probe_result: str | None = None
    working_methods: list[str] | None = None
    severity: str | None = None
    raw: str = ""
    source: str = ""


def strip_ansi(text: str) -> str:
    """Remove ANSI color codes from text."""
    return ANSI_PATTERN.sub("", text)


def extract_url_and_suffix(text: str) -> tuple[str | None, str]:
    """Extract URL and suffix from text like 'URL [SUCCESS] [200]'."""
    text = strip_ansi(text).strip()
    if not text:
        return None, ""
    if text.startswith("["):
        return None, text
    match = re.match(r"(https?://[^\s]+)(.*)", text)
    if match:
        url_str = match.group(1)
        suffix = match.group(2).strip()
        try:
            import httpx

            parsed = httpx.URL(url_str)
            if parsed.scheme in ("http", "https"):
                return str(parsed), suffix
        except Exception:
            pass
    try:
        import httpx

        parsed = httpx.URL(text)
        if parsed.scheme in ("http", "https"):
            return str(parsed), ""
    except Exception:
        pass
    return None, text


def extract_url(text: str) -> str | None:
    url, _ = extract_url_and_suffix(text)
    return url


def extract_suffix(text: str) -> str:
    _, suffix = extract_url_and_suffix(text)
    return suffix


class Parser(Protocol):
    name: str
    priority: int

    def parse(self, line: str) -> ParsedResult | None: ...


    def _extract_url(self, line: str) -> str | None:
        return extract_url(line)


class HttpxStatusParser:
    name = "httpx_status"
    priority = 100

    def parse(self, line: str) -> ParsedResult | None:
        line = line.strip()
        url = extract_url(line)
        if not url:
            return None
        suffix = extract_suffix(line)
        match = re.match(r"\[(\d+)\]$", suffix)
        if not match:
            return None
        try:
            status = int(match.group(1))
        except ValueError:
            return None
        return ParsedResult(
            url=url,
            status_code=status,
            raw=line,
            source="httpx",
        )


class HttpxProbeParser:
    name = "httpx_probe"
    priority = 90

    _pattern = re.compile(r"\[(SUCCESS|ERROR|FAILED)\]$", re.IGNORECASE)

    def parse(self, line: str) -> ParsedResult | None:
        line = line.strip()
        url = extract_url(line)
        if not url:
            return None
        suffix = extract_suffix(line)
        match = self._pattern.search(suffix)
        if not match:
            return None
        probe = match.group(1).upper()
        if probe == "FAILED":
            probe = "ERROR"
        return ParsedResult(
            url=url,
            probe_result=probe,
            raw=line,
            source="httpx",
        )


class HttpxCombinedParser:
    name = "httpx_combined"
    priority = 80

    _pattern = re.compile(r"\[(SUCCESS|ERROR|FAILED)\]\s+\[(\d+)\]$", re.IGNORECASE)

    def parse(self, line: str) -> ParsedResult | None:
        line = line.strip()
        url = extract_url(line)
        if not url:
            return None
        suffix = extract_suffix(line)
        match = self._pattern.search(suffix)
        if not match:
            return None
        probe = match.group(1).upper()
        if probe == "FAILED":
            probe = "ERROR"
        try:
            status = int(match.group(2))
        except ValueError:
            return None
        return ParsedResult(
            url=url,
            status_code=status,
            probe_result=probe,
            raw=line,
            source="httpx",
        )


class HttpxMethodsParser:
    name = "httpx_methods"
    priority = 70

    _pattern = re.compile(r"\[([A-Z,]+)\]$")
    _valid_methods = {"GET", "POST", "PUT", "DELETE", "PATCH", "HEAD", "OPTIONS"}

    def parse(self, line: str) -> ParsedResult | None:
        line = line.strip()
        url = extract_url(line)
        if not url:
            return None
        suffix = extract_suffix(line)
        match = self._pattern.search(suffix)
        if not match:
            return None
        methods_str = match.group(1)
        methods = [m.strip() for m in methods_str.split(",") if m.strip()]
        if not methods or not all(m in self._valid_methods for m in methods):
            return None
        return ParsedResult(
            url=url,
            working_methods=methods,
            raw=line,
            source="httpx",
        )


class HttpxFullParser:
    name = "httpx_full"
    priority = 60

    _pattern = re.compile(
        r"\[(SUCCESS|ERROR|FAILED)\]\s+\[(\d+)\]\s+\[([A-Z,]+)\]$", re.IGNORECASE
    )

    def parse(self, line: str) -> ParsedResult | None:
        line = line.strip()
        url = extract_url(line)
        if not url:
            return None
        suffix = extract_suffix(line)
        match = self._pattern.search(suffix)
        if not match:
            return None
        probe = match.group(1).upper()
        if probe == "FAILED":
            probe = "ERROR"
        try:
            status = int(match.group(2))
        except ValueError:
            return None
        methods_str = match.group(3)
        methods = [m.strip() for m in methods_str.split(",") if m.strip()]
        return ParsedResult(
            url=url,
            status_code=status,
            probe_result=probe,
            working_methods=methods if methods else None,
            raw=line,
            source="httpx",
        )


class NucleiTextParser:
    name = "nuclei_text"
    priority = 50

    _pattern = re.compile(
        r"^\[([^\]]+)\]\s+\[([^\]]+)\]\s+\[([^\]]+)\]\s+(\S+)$"
    )

    def parse(self, line: str) -> ParsedResult | None:
        match = self._pattern.match(line.strip())
        if not match:
            return None
        template_id = match.group(1)
        _proto = match.group(2)
        severity = match.group(3)
        url = extract_url(match.group(4))
        if not url:
            return None
        return ParsedResult(
            url=url,
            severity=severity.upper(),
            raw=line,
            source="nuclei",
        )


class PlainUrlParser:
    name = "plain_url"
    priority = 10

    def parse(self, line: str) -> ParsedResult | None:
        url = extract_url(line.strip())
        if not url:
            return None
        return ParsedResult(
            url=url,
            raw=line,
            source="plain",
        )


_parsers: list[type[Parser]] = [
    HttpxFullParser,
    HttpxCombinedParser,
    HttpxMethodsParser,
    HttpxStatusParser,
    HttpxProbeParser,
    NucleiTextParser,
    PlainUrlParser,
]


class ParserRegistry:
    _instances: list[Parser] = []
    _initialized = False

    @classmethod
    def _ensure_init(cls):
        if cls._initialized:
            return
        cls._instances = [p() for p in _parsers]
        cls._instances.sort(key=lambda p: p.priority, reverse=True)
        cls._initialized = True

    @classmethod
    def register(cls, parser: type[Parser]):
        cls._ensure_init()
        _parsers.append(parser)
        cls._instances.append(parser())
        cls._instances.sort(key=lambda p: p.priority, reverse=True)

    @classmethod
    def parse(cls, line: str) -> ParsedResult | None:
        cls._ensure_init()
        line = line.strip()
        if not line or line.startswith("#"):
            return None
        for parser in cls._instances:
            try:
                result = parser.parse(line)
                if result:
                    return result
            except Exception:
                continue
        return None


def parse_line(line: str) -> ParsedResult | None:
    return ParserRegistry.parse(line)