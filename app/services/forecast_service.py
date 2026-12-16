"""Evaluate the last observed year before fitting the next year's forecast."""
from collections import defaultdict
from dataclasses import dataclass, replace

import numpy as np

from app.analysis_domain import YearlyReader, YearValue
from app.errors import InvalidQueryError, UnknownIndicatorError
from app.ml.forecast import Explanation, ForecastQuery, ForecastReport, LagEffect, Prediction
from app.ml.metrics import regression_metrics
from app.ml.regressors import REGRESSORS, get_regressor, make_regressor, regressor_settings

MIN_TRAINING_ROWS = 10
SHAP_SAMPLE_LIMIT = 100
SHAP_SAMPLE_SEED = 42

CountryHistory = dict[int, YearValue]


@dataclass(frozen=True)
class ForecastExample:
    observation: YearValue
    previous_values: list[float]


def _previous_values(history: CountryHistory, target_year: int, lag_count: int) -> list[float] | None:
    """Return consecutive years, newest first. An older year cannot fill a gap."""
    previous_values = []
    for lag in range(1, lag_count + 1):
        previous_year = target_year - lag
        if previous_year not in history:
            return None
        previous_values.append(history[previous_year].value)
    return previous_values


def _split_by_year(histories: dict[str, CountryHistory], test_year: int, lag_count: int):
    training_examples = []
    test_examples = []
    for history in histories.values():
        for year, observation in history.items():
            previous_values = _previous_values(history, year, lag_count)
            if previous_values is None:
                continue
            example = ForecastExample(observation, previous_values)
            if year == test_year:
                test_examples.append(example)
            else:
                training_examples.append(example)

    if len(training_examples) < MIN_TRAINING_ROWS or not test_examples:
        raise InvalidQueryError('Need at least ten training rows and one complete final-year row.')
    return training_examples, test_examples


def _fit_model(settings: ForecastQuery, examples: list[ForecastExample]):
    model = make_regressor(settings.algorithm, settings.parameters)
    training_features = np.array([example.previous_values for example in examples])
    target_values = [example.observation.value for example in examples]
    return model.fit(training_features, target_values)


def _predict_test_year(model, test_examples: list[ForecastExample]) -> tuple[Prediction, ...]:
    test_features = np.array([example.previous_values for example in test_examples])
    predictions = []
    for example, prediction in zip(test_examples, model.predict(test_features), strict=True):
        observation = example.observation
        predictions.append(Prediction(
            country_iso3=observation.country_iso3,
            country_name=observation.country_name,
            actual=observation.value,
            predicted=max(0.0, float(prediction)),
            naive=example.previous_values[0],
        ))
    return tuple(predictions)


def explain(model, training_examples: list[ForecastExample], forecast_features: list[float]) -> Explanation:
    """Compare global importance with signed effects for the selected country."""
    import shap

    explainer = shap.TreeExplainer(model)
    sample_size = min(SHAP_SAMPLE_LIMIT, len(training_examples))
    random_generator = np.random.default_rng(SHAP_SAMPLE_SEED)
    sample_indices = random_generator.choice(len(training_examples), sample_size, replace=False)
    sample_features = np.array([training_examples[index].previous_values for index in sample_indices])
    mean_absolute_effects = np.abs(explainer.shap_values(sample_features)).mean(axis=0)
    country_contributions = explainer.shap_values(np.array([forecast_features]))[0]

    effects = []
    for index, observed_value in enumerate(forecast_features):
        effects.append(LagEffect(
            lag=index + 1,
            value=observed_value,
            importance=float(mean_absolute_effects[index]),
            contribution=float(country_contributions[index]),
        ))
    return Explanation(
        base_value=float(np.asarray(explainer.expected_value).item()),
        sample_count=sample_size,
        effects=tuple(effects),
    )


class ForecastService:
    def __init__(self, repository: YearlyReader):
        self.repository = repository

    @staticmethod
    def list_regressors():
        return REGRESSORS

    def _load_histories(self, indicator_code: str) -> dict[str, CountryHistory]:
        histories = defaultdict(dict)
        for observation in self.repository.all_yearly_values(indicator_code):
            histories[observation.country_iso3][observation.year] = observation
        return histories

    def evaluate(self, query: ForecastQuery) -> ForecastReport:
        if type(query.lags) is not int or not 1 <= query.lags <= 5:
            raise InvalidQueryError('Choose between one and five previous years.')
        parameters = regressor_settings(query.algorithm, query.parameters)
        settings = replace(query, parameters=parameters)
        if query.explain and not get_regressor(query.algorithm).explainable:
            raise InvalidQueryError('SHAP requires a tree model. Choose random forest.')

        indicator = self.repository.find_indicator(query.indicator_code)
        if indicator is None:
            raise UnknownIndicatorError(f'Unknown indicator {query.indicator_code!r}.')
        histories = self._load_histories(query.indicator_code)
        if query.country_iso3 not in histories:
            raise InvalidQueryError('No observations for the selected country and indicator.')

        selected_history = histories[query.country_iso3]
        test_year = max(year for history in histories.values() for year in history)
        forecast_year = test_year + 1
        forecast_features = _previous_values(selected_history, forecast_year, query.lags)
        if forecast_features is None:
            raise InvalidQueryError(
                f'The selected country needs {query.lags} consecutive years ending in {test_year}.'
            )

        # Both methods are scored on the same countries in the held-out year.
        training_examples, test_examples = _split_by_year(histories, test_year, query.lags)
        evaluation_model = _fit_model(settings, training_examples)
        test_predictions = _predict_test_year(evaluation_model, test_examples)
        actual_values = [prediction.actual for prediction in test_predictions]
        model_values = [prediction.predicted for prediction in test_predictions]
        baseline_values = [prediction.naive for prediction in test_predictions]
        model_scores = regression_metrics(actual_values, model_values)
        baseline_scores = regression_metrics(actual_values, baseline_values)

        # The final model can now learn from the test year as well.
        all_examples = training_examples + test_examples
        final_model = _fit_model(settings, all_examples)
        next_prediction = final_model.predict(np.array([forecast_features]))[0]
        explanation = explain(final_model, all_examples, forecast_features) if query.explain else None

        return ForecastReport(
            settings=settings,
            indicator=indicator,
            history=tuple(selected_history[year] for year in sorted(selected_history)),
            test_year=test_year,
            training_count=len(training_examples),
            predictions=test_predictions,
            metrics=model_scores,
            baseline=baseline_scores,
            next_year=forecast_year,
            predicted=max(0.0, float(next_prediction)),
            naive=forecast_features[0],
            explanation=explanation,
        )
