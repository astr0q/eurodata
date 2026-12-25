"""Exceptions. Every message says what went wrong and what to try."""


class EurodataError(Exception):
    """Base class: catch this to catch any error raised on purpose by the library."""


class UnknownIndicatorError(EurodataError):
    """The indicator text matches no catalog id or alias."""


class UnknownCountryError(EurodataError):
    """The country name or code is not recognised."""


class CountryNotSupportedError(EurodataError):
    """No source covers the requested countries for this indicator."""


class SourceUnavailableError(EurodataError):
    """The source could not be reached or kept failing."""


class NoDataError(EurodataError):
    """The request is valid but the source returned no observations."""


class SchemaError(EurodataError):
    """A source produced a table that breaks the output format (a bug in the adapter)."""
