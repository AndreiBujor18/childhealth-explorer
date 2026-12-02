"""Plain country-level inputs shared by statistics and machine learning."""
from dataclasses import dataclass
from typing import Protocol
from app.domain import IndicatorInfo


@dataclass(frozen=True)
class CountryMean:
    country_iso3: str
    country_name: str
    region: str | None
    indicator_code: str
    mean: float | None
    available_years: int


class AnalysisReader(Protocol):
    def find_indicator(self, code: str) -> IndicatorInfo | None: ...

    def country_means(self, indicator_codes: tuple[str, ...], first_year: int,
                      last_year: int) -> tuple[CountryMean, ...]: ...
