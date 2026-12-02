"""Fictional, reproducible countries for ML tests; never imported into the real database."""
import numpy as np
from app.analysis_domain import CountryMean
from app.domain import IndicatorInfo
from app.services.classification_service import FEATURES, TARGET


class SyntheticCountryReader:
    def __init__(self, early, late):
        self.early = list(early)
        self.late = list(late)
        self.calls = []

    def find_indicator(self, code):
        return IndicatorInfo(code, code, None) if code in (*FEATURES, TARGET) else None

    def country_means(self, indicator_codes, first_year, last_year):
        self.calls.append((indicator_codes, first_year, last_year))
        rows = self.early if first_year == 2000 else self.late
        return tuple(row for row in rows if row.indicator_code in indicator_codes)


def synthetic_reader(count=180, seed=218):
    """Early features contain a signal with deliberate label noise, not future outcomes."""
    rng = np.random.default_rng(seed)
    early, late = [], []
    for index in range(count):
        signal = (index + 0.5) / count * 2 - 1
        noisy_label = int(signal > 0)
        if index % 13 == 3:
            noisy_label = 1 - noisy_label
        iso3 = chr(65 + index // 676) + chr(65 + index // 26 % 26) + chr(65 + index % 26)
        name = f'Fictional country {index + 1}'
        initial = 80 - 20 * signal
        reduction = 65 if noisy_label else 30
        values = (70 + 20 * signal + rng.normal(0, 1),
                  10000 * 10 ** (0.7 * signal + rng.normal(0, 0.02)),
                  6 + 2 * signal + rng.normal(0, 0.1))
        for code, value in zip(FEATURES, values):
            if code == FEATURES[0] and index % 17 == 2:
                value = None
            early.append(CountryMean(iso3, name, 'Test region', code, value, 5))
        early.append(CountryMean(iso3, name, 'Test region', TARGET, initial, 5))
        late.append(CountryMean(iso3, name, 'Test region', TARGET, initial * (1 - reduction / 100), 5))
    return SyntheticCountryReader(early, late)
