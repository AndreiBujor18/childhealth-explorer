function isValidNumber(value, parameter) {
  if (!Number.isFinite(value)) return false;
  if (parameter.type === 'integer' && !Number.isInteger(value)) return false;
  if (parameter.minimum != null && value < parameter.minimum) return false;
  if (parameter.maximum != null && value > parameter.maximum) return false;
  return true;
}

export function validateParameters(values, algorithm) {
  for (const parameter of algorithm.parameters) {
    const value = values[parameter.name];
    if (parameter.type === 'choice') {
      if (!parameter.choices.includes(value)) {
        throw new Error(`Choose a valid ${parameter.label.toLowerCase()}.`);
      }
    } else if (!isValidNumber(value, parameter)) {
      throw new Error(`Enter a valid value for ${parameter.label.toLowerCase()}.`);
    }
  }
}
