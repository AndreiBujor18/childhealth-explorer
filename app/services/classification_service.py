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


def _index_means(rows):
    means = {}
    for row in rows:
        key = (row.country_iso3, row.indicator_code)
        if key in means:
            raise InvalidQueryError('The country dataset contains duplicate indicator aggregates.')
        means[key] = row
    return means


def _holdout_indices(labels, query: ClassificationQuery):
    try:
        training_indices, test_indices = train_test_split(
            np.arange(len(labels)),
            test_size=query.test_size,
            random_state=query.random_state,
            stratify=labels,
        )
    except ValueError as error:
        raise InvalidQueryError(
            'The holdout split must leave both classes in training and testing. '
            'Use a larger dataset or a different holdout fraction.'
        ) from error
    if len(set(labels[training_indices])) != 2 or len(set(labels[test_indices])) != 2:
        raise InvalidQueryError('The holdout split must contain both classes in training and testing.')
    return training_indices, test_indices


def _classification_pipeline(query: ClassificationQuery, parameters: dict) -> Pipeline:
    # Imputation and scaling must learn only from each fold's training countries.
    imputer = SimpleImputer(strategy=query.imputation, keep_empty_features=True)
    steps = [('imputer', imputer)]
    if query.scale:
        steps.append(('scaler', StandardScaler()))
    classifier = create_estimator(query.algorithm, parameters, random_state=query.random_state)
    steps.append(('classifier', classifier))
    return Pipeline(steps)


class ClassificationService:
    def __init__(self, repository: AnalysisReader):
        self._repository = repository

    @staticmethod
    def list_algorithms():
        return ALGORITHMS

    def build_dataset(self, query: ClassificationQuery) -> ClassificationDataset:
        """Use only early features; later mortality supplies the label and never a feature."""
        _validate(query)
        return self._build_dataset(query)

    def _build_dataset(self, query: ClassificationQuery) -> ClassificationDataset:
        for code in (*FEATURES, TARGET):
            if self._repository.find_indicator(code) is None:
                raise UnknownIndicatorError(f'Unknown indicator {code!r}.')
        early_rows = self._repository.country_means((*FEATURES, TARGET), query.first_year, query.last_year)
        outcome_rows = self._repository.country_means((TARGET,), query.outcome_first_year, query.outcome_last_year)

        early_means = _index_means(early_rows)
        outcome_means = _index_means(outcome_rows)
        countries = {row.country_iso3: row.country_name for row in (*early_rows, *outcome_rows)}
        early_year_count = query.last_year - query.first_year + 1
        outcome_year_count = query.outcome_last_year - query.outcome_first_year + 1
        samples = []
        exclusions = []
        partially_missing_count = 0
        incomplete_years_count = 0

        for iso3, country_name in sorted(countries.items()):
            initial_row = early_means.get((iso3, TARGET))
            final_row = outcome_means.get((iso3, TARGET))
            initial_mortality = _number(initial_row.mean) if initial_row else None
            final_mortality = _number(final_row.mean) if final_row else None
            if initial_mortality is None or final_mortality is None:
                reason = 'Missing mortality in one or both periods.'
                exclusions.append(ClassificationExclusion(iso3, country_name, reason))
                continue
            if initial_mortality <= 0 or final_mortality < 0:
                reason = 'Mortality cannot define a valid reduction.'
                exclusions.append(ClassificationExclusion(iso3, country_name, reason))
                continue

            reduction_percent = 100.0 * ((initial_mortality - final_mortality) / initial_mortality)
            if not isfinite(reduction_percent):
                reason = 'Mortality reduction is not finite.'
                exclusions.append(ClassificationExclusion(iso3, country_name, reason))
                continue

            feature_values = []
            used_early_rows = [initial_row]
            for code in FEATURES:
                feature_row = early_means.get((iso3, code))
                value = _number(feature_row.mean) if feature_row else None
                if value is not None and code == 'NY.GDP.PCAP.PP.KD':
                    value = float(np.log10(value)) if value > 0 else None
                feature_values.append(np.nan if value is None else value)
                if value is not None:
                    used_early_rows.append(feature_row)

            missing_features = sum(np.isnan(value) for value in feature_values)
            if missing_features == len(FEATURES):
                reason = 'All early-period features are missing.'
                exclusions.append(ClassificationExclusion(iso3, country_name, reason))
                continue
            if missing_features > 0:
                partially_missing_count += 1

            incomplete_early_period = any(row.available_years < early_year_count for row in used_early_rows)
            if incomplete_early_period or final_row.available_years < outcome_year_count:
                incomplete_years_count += 1
            samples.append(CountrySample(
                country_iso3=iso3,
                country_name=country_name,
                features=tuple(feature_values),
                label=int(reduction_percent >= query.reduction_threshold_percent),
                reduction_percent=reduction_percent,
            ))
        return ClassificationDataset(
            samples=tuple(samples),
            exclusions=tuple(exclusions),
            partially_missing_count=partially_missing_count,
            incomplete_years_count=incomplete_years_count,
        )

    def evaluate(self, query: ClassificationQuery) -> ClassificationReport:
        parameters = _validate(query)
        dataset = self._build_dataset(query)
        samples = dataset.samples
        labels = np.asarray([sample.label for sample in samples], dtype=int)
        class_counts = tuple(int(np.count_nonzero(labels == label)) for label in (0, 1))
        if min(class_counts) < 2:
            raise InvalidQueryError('At least two countries in each outcome class are needed for validation. '
                                    f'Available classes: negative={class_counts[0]}, positive={class_counts[1]}.')
        features = np.asarray([sample.features for sample in samples], dtype=float)
        if query.validation == 'holdout':
            training_indices, test_indices = _holdout_indices(labels, query)
            training_count = len(training_indices)
        else:
            # Leave-one-out evaluates each country once, training on all other countries.
            test_indices = np.arange(len(samples))
            training_count = len(samples) - 1
        if query.algorithm == 'knn' and parameters['k'] > training_count:
            raise InvalidQueryError(f'k must not exceed the smallest training fold ({training_count} countries).')

        pipeline = _classification_pipeline(query, parameters)
        if query.validation == 'holdout':
            pipeline.fit(features[training_indices], labels[training_indices])
            predictions = pipeline.predict(features[test_indices])
        else:
            predictions = cross_val_predict(pipeline, features, labels, cv=LeaveOneOut(), n_jobs=1)

        confusion_matrix, metrics = binary_metrics(labels[test_indices], predictions)
        country_predictions = []
        for index, predicted_label in zip(test_indices, predictions, strict=True):
            sample = samples[index]
            country_predictions.append(CountryPrediction(
                country_iso3=sample.country_iso3,
                country_name=sample.country_name,
                actual=sample.label,
                predicted=int(predicted_label),
                reduction_percent=sample.reduction_percent,
            ))

        settings = ClassificationSettings(
            algorithm=query.algorithm,
            parameters=parameters,
            validation=query.validation,
            first_year=query.first_year,
            last_year=query.last_year,
            outcome_first_year=query.outcome_first_year,
            outcome_last_year=query.outcome_last_year,
            reduction_threshold_percent=query.reduction_threshold_percent,
            test_size=query.test_size,
            random_state=query.random_state,
            scale=query.scale,
            imputation=query.imputation,
        )
        warnings = ['Retrospective country-level association; this does not establish causation.',
                    'Changing the seed or threshold after inspecting scores can overstate performance.']
        if len(samples) < 50:
            warnings.append('Few countries are available; scores can change substantially with the split.')
        if dataset.partially_missing_count:
            warnings.append('Partially missing features are imputed using only each training fold.')
        if dataset.incomplete_years_count:
            warnings.append(f'{dataset.incomplete_years_count} included countries have an aggregate '
                            'based on fewer years than requested.')
        return ClassificationReport(
            settings=settings,
            sample_count=len(samples),
            training_count=training_count,
            evaluated_count=len(test_indices),
            class_counts=class_counts,
            feature_names=FEATURE_NAMES,
            partially_missing_count=dataset.partially_missing_count,
            exclusions=dataset.exclusions,
            confusion_matrix=confusion_matrix,
            metrics=metrics,
            predictions=tuple(country_predictions),
            warnings=tuple(warnings),
        )
