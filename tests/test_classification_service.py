"""Classification uses country samples, training-only transformations and honest validation."""
from dataclasses import replace
import numpy as np
import pytest
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import StandardScaler
from app.analysis_domain import CountryMean
from app.errors import InvalidQueryError, UnknownIndicatorError
from app.ml.domain import ClassificationQuery
from app.services.classification_service import ClassificationService, FEATURES, TARGET
from tests.synthetic_countries import synthetic_reader


def test_country_dataset_transforms_only_early_gdp_and_builds_relative_mortality_labels():
    repository = synthetic_reader()
    service = ClassificationService(repository)
    dataset = service.build_dataset(ClassificationQuery('knn'))
    assert len(dataset.samples) == 180
    assert len({sample.country_iso3 for sample in dataset.samples}) == 180
    first_gdp = next(row.mean for row in repository.early if row.indicator_code == FEATURES[1])
    assert dataset.samples[0].features[1] == pytest.approx(np.log10(first_gdp))
    assert set(sample.label for sample in dataset.samples) == {0, 1}
    assert dataset.partially_missing_count > 0
    assert repository.calls == [((*FEATURES, TARGET), 2000, 2004), ((TARGET,), 2015, 2019)]
    assert service.list_algorithms()[0].name == 'baseline'


@pytest.mark.parametrize('algorithm', ['knn', 'svm'])
@pytest.mark.parametrize('validation', ['holdout', 'loo'])
def test_two_algorithms_learn_imperfect_synthetic_signal_and_beat_baseline(algorithm, validation):
    service = ClassificationService(synthetic_reader())
    query = ClassificationQuery(algorithm, validation=validation)
    report = service.evaluate(query)
    baseline = service.evaluate(replace(query, algorithm='baseline', parameters={}))
    assert report.sample_count == 180
    assert report.metrics.accuracy > baseline.metrics.accuracy + 0.15
    assert 0.75 < report.metrics.accuracy < 1
    assert sum(map(sum, report.confusion_matrix)) == report.evaluated_count
    assert report.training_count == (135 if validation == 'holdout' else 179)
    assert report.evaluated_count == (45 if validation == 'holdout' else 180)
    assert report.settings.reduction_threshold_percent == 50


def test_identical_settings_use_identical_held_out_countries_across_algorithms():
    service = ClassificationService(synthetic_reader())
    reports = [service.evaluate(ClassificationQuery(name, random_state=37)) for name in ('baseline', 'knn', 'svm')]
    countries = [[item.country_iso3 for item in report.predictions] for report in reports]
    assert countries[0] == countries[1] == countries[2]
    assert reports[1] == service.evaluate(ClassificationQuery('knn', random_state=37))


def test_missing_targets_all_missing_features_and_invalid_gdp_are_reported():
    repository = synthetic_reader(20)
    missing_target = repository.late[0].country_iso3
    missing_features = repository.late[1].country_iso3
    nonpositive_gdp = repository.late[2].country_iso3
    repository.late = [row for row in repository.late if row.country_iso3 != missing_target]
    repository.early = [replace(row, mean=None)
                        if row.country_iso3 == missing_features and row.indicator_code in FEATURES
                        else replace(row, mean=0)
                        if row.country_iso3 == nonpositive_gdp and row.indicator_code == FEATURES[1]
                        else row for row in repository.early]
    dataset = ClassificationService(repository).build_dataset(ClassificationQuery('knn'))
    assert len(dataset.samples) == 18
    assert {row.country_iso3 for row in dataset.exclusions} == {missing_target, missing_features}
    retained = next(sample for sample in dataset.samples if sample.country_iso3 == nonpositive_gdp)
    assert np.isnan(retained.features[1])


def test_holdout_imputer_and_scaler_are_fitted_only_on_training_countries(monkeypatch):
    import app.services.classification_service as module
    imputer_training, scaler_training = [], []

    class ObservedImputer(SimpleImputer):
        def fit(self, X, y=None):
            imputer_training.append(X.copy())
            return super().fit(X, y)

    class ObservedScaler(StandardScaler):
        def fit(self, X, y=None, sample_weight=None):
            scaler_training.append(X.copy())
            return super().fit(X, y, sample_weight)

    monkeypatch.setattr(module, 'SimpleImputer', ObservedImputer)
    monkeypatch.setattr(module, 'StandardScaler', ObservedScaler)
    service = ClassificationService(synthetic_reader(20))
    dataset = service.build_dataset(ClassificationQuery('knn'))
    report = service.evaluate(ClassificationQuery('knn'))
    held_out = {item.country_iso3 for item in report.predictions}
    expected = [sample.features for sample in dataset.samples if sample.country_iso3 not in held_out]
    assert len(imputer_training) == len(scaler_training) == 1
    assert len(imputer_training[0]) == len(scaler_training[0]) == 15
    np.testing.assert_allclose(np.sort(imputer_training[0], axis=0), np.sort(expected, axis=0), equal_nan=True)


def test_leave_one_out_fits_preprocessing_for_each_fold_and_keeps_empty_feature_columns(monkeypatch):
    import app.services.classification_service as module
    sizes = []

    class ObservedImputer(SimpleImputer):
        def fit(self, X, y=None):
            sizes.append(len(X))
            return super().fit(X, y)

    repository = synthetic_reader(8)
    first_country = repository.late[0].country_iso3
    repository.early = [replace(row, mean=None)
                        if row.indicator_code == FEATURES[2] and row.country_iso3 != first_country else row
                        for row in repository.early]
    monkeypatch.setattr(module, 'SimpleImputer', ObservedImputer)
    report = ClassificationService(repository).evaluate(ClassificationQuery('svm', validation='loo'))
    assert sizes == [7] * 8
    assert report.evaluated_count == 8


@pytest.mark.parametrize('changes', [
    {'first_year': 2005, 'last_year': 2004}, {'outcome_first_year': 2004}, {'last_year': 2015},
    {'validation': 'unknown'}, {'imputation': 'invalid'}, {'scale': 'true'}, {'random_state': True},
    {'random_state': -1}, {'first_year': 2000.0}, {'reduction_threshold_percent': float('nan')},
    {'reduction_threshold_percent': 0}, {'test_size': True}, {'test_size': 1.0},
])
def test_invalid_settings_are_rejected_before_fetching_data(changes):
    repository = synthetic_reader()
    with pytest.raises(InvalidQueryError):
        ClassificationService(repository).evaluate(replace(ClassificationQuery('knn'), **changes))
    assert not repository.calls


def test_missing_indicator_rejected_and_duplicate_country_rows_cannot_inflate_samples():
    repository = synthetic_reader()
    repository.find_indicator = lambda code: None
    with pytest.raises(UnknownIndicatorError):
        ClassificationService(repository).evaluate(ClassificationQuery('knn'))
    repository = synthetic_reader()
    repository.early.append(repository.early[0])
    with pytest.raises(InvalidQueryError, match='duplicate'):
        ClassificationService(repository).evaluate(ClassificationQuery('knn'))


def test_one_class_too_small_k_and_impossible_holdout_are_rejected():
    service = ClassificationService(synthetic_reader(8))
    with pytest.raises(InvalidQueryError, match='each outcome class'):
        service.evaluate(ClassificationQuery('knn', reduction_threshold_percent=99))
    with pytest.raises(InvalidQueryError, match='smallest training fold'):
        service.evaluate(ClassificationQuery('knn', parameters={'k': 8}, validation='loo'))
    with pytest.raises(InvalidQueryError, match='holdout split'):
        service.evaluate(ClassificationQuery('knn', test_size=0.1))


def test_incomplete_aggregate_years_generate_an_explicit_warning():
    repository = synthetic_reader(20)
    repository.early[0] = replace(repository.early[0], available_years=2)
    report = ClassificationService(repository).evaluate(ClassificationQuery('baseline'))
    assert any('fewer years' in warning for warning in report.warnings)


def test_exact_threshold_is_inclusive_and_future_target_never_enters_features():
    repository = synthetic_reader(20)
    country = repository.late[0].country_iso3
    initial = next(row.mean for row in repository.early if row.country_iso3 == country and row.indicator_code == TARGET)
    repository.late[0] = CountryMean(country, 'Changed outcome only', None, TARGET, initial / 2, 5)
    first = ClassificationService(repository).build_dataset(ClassificationQuery('knn')).samples[0]
    assert first.label == 1 and first.reduction_percent == 50
    repository.late[0] = replace(repository.late[0], mean=initial * 0.9)
    second = ClassificationService(repository).build_dataset(ClassificationQuery('knn')).samples[0]
    assert second.label == 0
    assert first.features == second.features
