import { validateParameters } from './parameters.js';

export function validateForecast(query, model) {
  if (!model || !query.indicator_code || !query.country_iso3) {
    throw new Error('Choose an indicator, country and model.');
  }
  if (!Number.isInteger(query.lags) || query.lags < 1 || query.lags > 5) {
    throw new Error('Choose one to five previous years.');
  }
  validateParameters(query.parameters, model);
}

export function formatValue(value) {
  if (value == null) return '—';
  return value.toLocaleString('en-US', { maximumFractionDigits: 4 });
}

export function verdict({ metrics, baseline, indicator, settings }) {
  if (settings.algorithm === 'naive') {
    return 'This is the reference forecast. Run the random forest to compare errors.';
  }

  const maeImprovement = baseline.mae - metrics.mae;
  const absoluteDifference = Math.abs(maeImprovement);
  if (absoluteDifference < 1e-10) return 'Both forecasts have the same mean absolute error.';

  const direction = maeImprovement > 0 ? 'lower' : 'higher';
  const amount = absoluteDifference < 0.0001 ? 'less than 0.0001' : formatValue(absoluteDifference);
  return `Random forest MAE is ${direction} by ${amount} ${indicator.unit ?? 'units'} compared with the last value.`;
}
