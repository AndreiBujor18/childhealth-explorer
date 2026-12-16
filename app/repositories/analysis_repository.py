"""Read annual observations and country means for one provider and both sexes."""
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.analysis_domain import CountryMean, YearValue
from app.domain import IndicatorInfo
from app.errors import InvalidQueryError
from app.models import Country, Indicator, Observation, Sex, Source


# The same indicator code can appear in more than one provider's data.
PROVIDERS = {
    'IM_MCV1': 'unicef',
    'IM_DTP3': 'unicef',
    'SH.DYN.MORT': 'worldbank',
    'NY.GDP.PCAP.PP.KD': 'worldbank',
    'SH.XPD.CHEX.GD.ZS': 'worldbank',
    'SH.H2O.BASW.ZS': 'worldbank',
    'SH.STA.BASS.ZS': 'worldbank',
}


class AnalysisRepository:
    def __init__(self, session: Session):
        self._session = session

    def _indicator(self, code: str):
        statement = (
            select(Indicator.indicator_id, Indicator.code, Indicator.name, Indicator.unit)
            .join(Source)
            .where(Indicator.code == code)
        )
        if code in PROVIDERS:
            statement = statement.where(Source.name == PROVIDERS[code])
        matches = self._session.execute(statement).all()
        if len(matches) > 1:
            raise InvalidQueryError('The indicator code is ambiguous across providers.')
        return matches[0] if matches else None

    def find_indicator(self, code: str) -> IndicatorInfo | None:
        indicator = self._indicator(code)
        if indicator is None:
            return None
        return IndicatorInfo(indicator.code, indicator.name, indicator.unit)

    def all_yearly_values(self, code: str) -> tuple[YearValue, ...]:
        """One observed value per country and calendar year, including flagged values."""
        indicator = self._indicator(code)
        if indicator is None:
            return ()

        statement = (
            select(Country.iso3, Country.name, Observation.year, Observation.value)
            .select_from(Observation)
            .join(Country)
            .where(
                Observation.indicator_id == indicator.indicator_id,
                Observation.sex == Sex.BOTH.value,
                Observation.value.is_not(None),
            )
            .order_by(Country.iso3, Observation.year)
        )
        return tuple(
            YearValue(country_iso3, country_name, year, float(value))
            for country_iso3, country_name, year, value in self._session.execute(statement)
        )

    def country_means(
        self, indicator_codes: tuple[str, ...], first_year: int, last_year: int
    ) -> tuple[CountryMean, ...]:
        indicator_ids = []
        for code in dict.fromkeys(indicator_codes):
            indicator = self._indicator(code)
            if indicator is not None:
                indicator_ids.append(indicator.indicator_id)
        if not indicator_ids:
            return ()

        statement = (
            select(
                Country.iso3,
                Country.name,
                Country.region,
                Indicator.code,
                func.avg(Observation.value).label('mean_value'),
                func.count(Observation.value).label('available_years'),
            )
            .select_from(Observation)
            .join(Country)
            .join(Indicator)
            .where(
                Indicator.indicator_id.in_(indicator_ids),
                Observation.sex == Sex.BOTH.value,
                Observation.year.between(first_year, last_year),
            )
            .group_by(Country.iso3, Country.name, Country.region, Indicator.code)
            .order_by(Country.iso3, Indicator.code)
        )
        return tuple(
            CountryMean(
                country_iso3=row.iso3,
                country_name=row.name,
                region=row.region,
                indicator_code=row.code,
                mean=float(row.mean_value) if row.mean_value is not None else None,
                available_years=row.available_years,
            )
            for row in self._session.execute(statement)
        )
