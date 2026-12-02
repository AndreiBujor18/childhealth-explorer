import test from 'node:test';
import assert from 'node:assert/strict';
import { indicatorLabel, numberText, pValueText, validateRelationship } from '../../app/static/js/analysis-model.js';

const query = { x_code: 'MCV', y_code: 'MORT', control_code: 'GDP', first_year: 2015, last_year: 2019 };

test('relationship rejects duplicate roles and invalid year ranges before a request', () => {
  assert.doesNotThrow(() => validateRelationship(query));
  assert.doesNotThrow(() => validateRelationship({ ...query, control_code: '' }));
  for (const change of [{ x_code: '' }, { y_code: 'MCV' }, { control_code: 'MORT' }, { first_year: 2020 }, { last_year: NaN }]) {
    assert.throws(() => validateRelationship({ ...query, ...change }));
  }
});

test('formatting distinguishes exact zero, missing estimates, small p-values and log scales', () => {
  assert.equal(numberText(0), '0'); assert.equal(numberText(null), '—');
  assert.equal(pValueText(0.00001), '< 0.001'); assert.equal(pValueText(0.25), '0.25');
  assert.equal(indicatorLabel({ code: 'GDP', name: 'Income', unit: '$' }, ['GDP']), 'log₁₀ Income ($)');
});
