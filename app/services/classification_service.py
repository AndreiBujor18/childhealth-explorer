"""Country-level retrospective classification with preprocessing inside each training fold."""
from dataclasses import dataclass
from math import isfinite
from numbers import Real
import numpy as np
from sklearn.impute import SimpleImputer
from sklearn.model_selection import LeaveOneOut, cross_val_predict, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from app.analysis_domain import AnalysisReader
from app.errors import InvalidQueryError, UnknownIndicatorError
from app.ml.algorithms import ALGORITHMS, create_estimator, validate_parameters
from app.ml.domain import (ClassificationExclusion, ClassificationQuery, ClassificationReport,
                           ClassificationSettings, CountryPrediction)
from app.ml.metrics import binary_metrics

TARGET = 'SH.DYN.MORT'
FEATURES = ('IM_MCV1', 'NY.GDP.PCAP.PP.KD', 'SH.XPD.CHEX.GD.ZS')
FEATURE_NAMES = ('Measles vaccination (%)', 'log10 GDP per capita, PPP', 'Health expenditure (% GDP)')


@dataclass(frozen=True)
class CountrySample:
    country_iso3: str
    country_name: str
    features: tuple[float, ...]
    label: int
    reduction_percent: float


@dataclass(frozen=True)
class ClassificationDataset:
    samples: tuple[CountrySample, ...]
    exclusions: tuple[ClassificationExclusion, ...]
    partially_missing_count: int
    incomplete_years_count: int


def _finite_number(value, name, minimum, maximum, *, integer=False):
    if isinstance(value, bool) or not isinstance(value, Real) or not isfinite(value):
        raise InvalidQueryError(f'{name} must be a finite number.')
    if integer and not isinstance(value, int):
        raise InvalidQueryError(f'{name} must be an integer.')
    if not minimum <= value <= maximum:
        raise InvalidQueryError(f'{name} must be between {minimum} and {maximum}.')


def _validate(query):
    parameters = validate_parameters(query.algorithm, query.parameters)
    for name in ('first_year', 'last_year', 'outcome_first_year', 'outcome_last_year'):
        _finite_number(getattr(query, name), name, 1900, 2100, integer=True)
    if query.first_year > query.last_year or query.outcome_first_year > query.outcome_last_year:
        raise InvalidQueryError('Start years must not be later than end years.')
    if query.last_year >= query.outcome_first_year:
        raise InvalidQueryError('The feature period must end before the outcome period begins.')
    _finite_number(query.reduction_threshold_percent, 'Reduction threshold', 0.001, 100)
    _finite_number(query.test_size, 'Holdout fraction', 0.1, 0.5)
    _finite_number(query.random_state, 'Random seed', 0, 2**32 - 1, integer=True)
    if query.validation not in ('holdout', 'loo'):
        raise InvalidQueryError('Validation must be holdout or loo.')
    if not isinstance(query.scale, bool):
        raise InvalidQueryError('Scaling must be true or false.')
    if query.imputation not in ('median', 'mean'):
        raise InvalidQueryError('Imputation must be median or mean.')
    return parameters


def _number(value):
    if value is None:
        return None
    try:
        value = float(value)
    except (ValueError, TypeError, OverflowError):
        return None
    return value if isfinite(value) else None


class ClassificationService:
    def __init__(self, repository: AnalysisReader):
        self._repository = repository

    @staticmethod
    def list_algorithms():
        return ALGORITHMS

    def build_dataset(self, query: ClassificationQuery) -> ClassificationDataset:
        """Use only early features; later mortality supplies the label and never a feature."""
        _validate(query)
        for code in (*FEATURES, TARGET):
            if self._repository.find_indicator(code) is None:
                raise UnknownIndicatorError(f'Unknown indicator {code!r}.')
        early_rows = self._repository.country_means((*FEATURES, TARGET), query.first_year, query.last_year)
        late_rows = self._repository.country_means((TARGET,), query.outcome_first_year, query.outcome_last_year)

        def index(rows):
            result = {}
            for row in rows:
                key = (row.country_iso3, row.indicator_code)
                if key in result:
                    raise InvalidQueryError('The country dataset contains duplicate indicator aggregates.')
                result[key] = row
            return result

        early, late = index(early_rows), index(late_rows)
        countries = {row.country_iso3: row.country_name for row in (*early_rows, *late_rows)}
        samples, exclusions = [], []
        partial, incomplete_years = 0, 0
        for iso3, name in sorted(countries.items()):
            initial_row = early.get((iso3, TARGET))
            final_row = late.get((iso3, TARGET))
            initial = _number(initial_row.mean) if initial_row else None
            final = _number(final_row.mean) if final_row else None
            if initial is None or final is None:
                exclusions.append(ClassificationExclusion(iso3, name, 'Missing mortality in one or both periods.'))
                continue
            if initial <= 0 or final < 0:
                exclusions.append(ClassificationExclusion(iso3, name, 'Mortality cannot define a valid reduction.'))
                continue
            reduction = 100.0 * ((initial - final) / initial)
            if not isfinite(reduction):
                exclusions.append(ClassificationExclusion(iso3, name, 'Mortality reduction is not finite.'))
                continue
            feature_values, used_rows = [], [initial_row, final_row]
            for code in FEATURES:
                row = early.get((iso3, code))
                value = _number(row.mean) if row else None
                if value is not None and code == 'NY.GDP.PCAP.PP.KD':
                    value = float(np.log10(value)) if value > 0 else None
                feature_values.append(np.nan if value is None else value)
                if row and value is not None:
                    used_rows.append(row)
            missing = sum(np.isnan(value) for value in feature_values)
            if missing == len(FEATURES):
                exclusions.append(ClassificationExclusion(iso3, name, 'All early-period features are missing.'))
                continue
            partial += missing > 0
            # Report incomplete source coverage rather than silently pretending all five years exist.
            early_length = query.last_year - query.first_year + 1
            late_length = query.outcome_last_year - query.outcome_first_year + 1
            incomplete_years += any(row.available_years < (late_length if row is final_row else early_length)
                                    for row in used_rows)
            samples.append(CountrySample(iso3, name, tuple(feature_values),
                                         int(reduction >= query.reduction_threshold_percent), reduction))
        return ClassificationDataset(tuple(samples), tuple(exclusions), int(partial), int(incomplete_years))

    def evaluate(self, query: ClassificationQuery) -> ClassificationReport:
        parameters = _validate(query)
        dataset = self.build_dataset(query)
        samples = dataset.samples
        labels = np.asarray([sample.label for sample in samples], dtype=int)
        class_counts = tuple(int(np.count_nonzero(labels == label)) for label in (0, 1))
        if min(class_counts) < 2:
            raise InvalidQueryError('At least two countries in each outcome class are needed for validation. '
                                    f'Available classes: negative={class_counts[0]}, positive={class_counts[1]}.')
        features = np.asarray([sample.features for sample in samples], dtype=float)
        indices = np.arange(len(samples))
        if query.validation == 'holdout':
            try:
                train, evaluated = train_test_split(indices, test_size=query.test_size,
                                                    random_state=query.random_state, stratify=labels)
            except ValueError as exc:
                raise InvalidQueryError('The holdout split must leave both classes in training and testing. '
                                        'Use a larger dataset or a different holdout fraction.') from exc
            if len(set(labels[train])) != 2 or len(set(labels[evaluated])) != 2:
                raise InvalidQueryError('The holdout split must contain both classes in training and testing.')
            training_count = len(train)
        else:
            evaluated = indices
            training_count = len(samples) - 1
        if query.algorithm == 'knn' and parameters['k'] > training_count:
            raise InvalidQueryError(f'k must not exceed the smallest training fold ({training_count} countries).')
        steps = [('imputer', SimpleImputer(strategy=query.imputation, keep_empty_features=True))]
        if query.scale:
            steps.append(('scaler', StandardScaler()))
        steps.append(('classifier', create_estimator(query.algorithm, parameters,
                                                     random_state=query.random_state)))
        pipeline = Pipeline(steps)
        if query.validation == 'holdout':
            pipeline.fit(features[train], labels[train])
            predictions = pipeline.predict(features[evaluated])
        else:
            predictions = cross_val_predict(pipeline, features, labels, cv=LeaveOneOut(), n_jobs=1)
        matrix, metrics = binary_metrics(labels[evaluated], predictions)
        countries = tuple(CountryPrediction(samples[index].country_iso3, samples[index].country_name,
                                             int(labels[index]), int(predicted), samples[index].reduction_percent)
                          for index, predicted in zip(evaluated, predictions))
        settings = ClassificationSettings(query.algorithm, parameters, query.validation,
                                           query.first_year, query.last_year,
                                           query.outcome_first_year, query.outcome_last_year,
                                           query.reduction_threshold_percent, query.test_size,
                                           query.random_state, query.scale, query.imputation)
        warnings = ['Retrospective country-level association; this does not establish causation.',
                    'Changing the seed or threshold after inspecting scores can overstate performance.']
        if len(samples) < 50:
            warnings.append('Few countries are available; scores can change substantially with the split.')
        if dataset.partially_missing_count:
            warnings.append('Partially missing features are imputed using only each training fold.')
        if dataset.incomplete_years_count:
            warnings.append(f'{dataset.incomplete_years_count} included countries have an aggregate '
                            'based on fewer years than requested.')
        return ClassificationReport(settings, len(samples), training_count, len(evaluated), class_counts,
                                    FEATURE_NAMES, dataset.partially_missing_count, dataset.exclusions,
                                    matrix, metrics, countries, tuple(warnings))
