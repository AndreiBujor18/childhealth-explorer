/** Relationship form rules. No network or DOM access. */
import { validateYears } from './period-averages-model.js';

export const RELATIONSHIP_DEFAULTS = {
  x_code: 'IM_MCV1', y_code: 'SH.DYN.MORT', control_code: 'NY.GDP.PCAP.PP.KD',
};

export function validateRelationship(query) {
  validateYears(query.first_year, query.last_year);
  if (!query.x_code || !query.y_code) throw new Error('Choose an explanatory and an outcome indicator.');
  const codes = [query.x_code, query.y_code, query.control_code].filter(Boolean);
  if (new Set(codes).size !== codes.length) throw new Error('Choose different indicators for x, y and the control.');
}

export function numberText(value, digits = 3) {
  if (value === null || value === undefined || !Number.isFinite(value)) return '—';
  return new Intl.NumberFormat('en-GB', { maximumFractionDigits: digits }).format(value);
}

export function pValueText(value) {
  if (value === null || value === undefined) return '—';
  return value < 0.001 ? '< 0.001' : numberText(value, 3);
}

export function indicatorLabel(indicator, log10Codes = []) {
  const label = indicator.unit ? `${indicator.name} (${indicator.unit})` : indicator.name;
  return log10Codes.includes(indicator.code) ? `log₁₀ ${label}` : label;
}
