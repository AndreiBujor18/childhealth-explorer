from app.analysis_domain import YearValue
from app.domain import IndicatorInfo


class AnnualData:
    def __init__(self, start=2010):
        self.rows = [YearValue(code, country, year, offset + year - 2000)
                     for code, country, offset in [('ROU', 'Romania', 0), ('FRA', 'France', 100)]
                     for year in range(start, 2024) if (code, year) != ('FRA', 2016)]

    def find_indicator(self, code):
        if code == 'SH.DYN.MORT':
            return IndicatorInfo(code, 'Under-five mortality', 'per 1,000 live births')

    def all_yearly_values(self, code):
        return self.rows
