"""Country means computed in PostgreSQL, never across providers or sexes."""
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from app.analysis_domain import CountryMean
from app.domain import IndicatorInfo
from app.errors import InvalidQueryError
from app.models import Country, Indicator, Observation, Sex, Source


# These are the approved series, not interchangeable alternative mortality estimates.
PROVIDERS = {'IM_MCV1': 'unicef', 'IM_DTP3': 'unicef', 'SH.DYN.MORT': 'worldbank',
             'NY.GDP.PCAP.PP.KD': 'worldbank', 'SH.XPD.CHEX.GD.ZS': 'worldbank',
             'SH.H2O.BASW.ZS': 'worldbank', 'SH.STA.BASS.ZS': 'worldbank'}


class AnalysisRepository:
    def __init__(self, session: Session):
        self._session = session

    def _indicator(self, code: str):
        statement = (select(Indicator.indicator_id, Indicator.code, Indicator.name, Indicator.unit)
                     .join(Source).where(Indicator.code == code))
        if code in PROVIDERS:
            statement = statement.where(Source.name == PROVIDERS[code])
        rows = self._session.execute(statement).all()
        if len(rows) > 1:
            raise InvalidQueryError('The indicator code is ambiguous across providers.')
        return rows[0] if rows else None

    def find_indicator(self, code: str) -> IndicatorInfo | None:
        row = self._indicator(code)
        return IndicatorInfo(row.code, row.name, row.unit) if row else None

    def country_means(self, indicator_codes: tuple[str, ...], first_year: int,
                      last_year: int) -> tuple[CountryMean, ...]:
        ids = [row.indicator_id for code in dict.fromkeys(indicator_codes)
               if (row := self._indicator(code)) is not None]
        if not ids:
            return ()
        statement = (select(Country.iso3, Country.name, Country.region, Indicator.code,
                            func.avg(Observation.value), func.count(Observation.value))
                     .select_from(Observation).join(Country).join(Indicator)
                     .where(Indicator.indicator_id.in_(ids), Observation.sex == Sex.BOTH.value,
                            Observation.year.between(first_year, last_year))
                     .group_by(Country.iso3, Country.name, Country.region, Indicator.code)
                     .order_by(Country.iso3, Indicator.code))
        return tuple(CountryMean(iso3, name, region, code, float(mean) if mean is not None else None, n)
                     for iso3, name, region, code, mean, n in self._session.execute(statement))
