"""Small, synthetic examples for checking the predictions of the configured estimators."""
from statistics import mean

import pytest

from app.ml.algorithms import create_estimator
from app.ml.regressors import make_regressor


def test_majority_baseline_always_predicts_the_most_frequent_training_class():
    model = create_estimator('baseline', {}, random_state=42)
    model.fit([[1], [2], [3], [4]], [0, 0, 0, 1])

    # The input changes, but three out of four training labels are zero.
    assert model.predict([[0], [5]]).tolist() == [0, 0]


def test_knn_changes_its_vote_when_three_neighbours_replace_one():
    training_values = [[1], [4], [6]]
    training_labels = [0, 1, 0]
    test_value = [[3]]

    nearest = create_estimator('knn', {'k': 1}, random_state=42)
    nearest.fit(training_values, training_labels)
    # The nearest value is 4, with label 1.
    assert nearest.predict(test_value).tolist() == [1]

    three_neighbours = create_estimator('knn', {'k': 3}, random_state=42)
    three_neighbours.fit(training_values, training_labels)
    # All three vote. Two of them have label 0.
    assert three_neighbours.predict(test_value).tolist() == [0]


def test_linear_svm_separates_new_points_on_opposite_sides_of_the_boundary():
    model = create_estimator('svm', {'kernel': 'linear'}, random_state=42)
    model.fit([[1], [2], [6], [7]], [0, 0, 1, 1])

    # In this symmetric example the boundary lies halfway between 2 and 6.
    assert model.predict([[3], [5]]).tolist() == [0, 1]


def test_random_forest_averages_the_predictions_of_its_trees():
    forest = make_regressor('forest', {'n_estimators': 10, 'min_samples_leaf': 1})
    forest.fit([[2], [4], [6], [8]], [3, 5, 7, 9])
    test_value = [[5]]

    tree_predictions = [tree.predict(test_value)[0] for tree in forest.estimators_]
    assert len(tree_predictions) == 10
    assert len(set(tree_predictions)) > 1
    assert forest.predict(test_value)[0] == pytest.approx(mean(tree_predictions))
