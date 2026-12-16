export function node(tag, text = '', className = '') {
  const element = document.createElement(tag);
  element.textContent = text;
  if (className) element.className = className;
  return element;
}

function tableHeader(headings) {
  const header = document.createElement('thead');
  const row = document.createElement('tr');
  for (const heading of headings) {
    const cell = node('th', heading);
    cell.scope = 'col';
    row.append(cell);
  }
  header.append(row);
  return header;
}

function tableRow(values) {
  const row = document.createElement('tr');
  for (const [columnIndex, value] of values.entries()) {
    const isRowHeading = columnIndex === 0;
    const cell = isRowHeading ? node('th', '', 'country-row') : node('td', '', 'numeric');
    if (isRowHeading) cell.scope = 'row';

    if (value instanceof Node) {
      cell.append(value);
    } else {
      cell.textContent = String(value);
    }
    row.append(cell);
  }
  return row;
}

export function makeTable(table, caption, headings, rows) {
  const body = document.createElement('tbody');
  for (const values of rows) {
    body.append(tableRow(values));
  }
  table.replaceChildren(node('caption', caption), tableHeader(headings), body);
}

function parameterControl(parameter) {
  if (parameter.type === 'choice') {
    const select = document.createElement('select');
    for (const choice of parameter.choices) {
      const option = node('option', choice);
      option.value = choice;
      select.append(option);
    }
    return select;
  }

  const input = document.createElement('input');
  input.type = 'number';
  input.step = parameter.type === 'integer' ? '1' : 'any';
  input.required = true;
  if (parameter.minimum != null) input.min = String(parameter.minimum);
  if (parameter.maximum != null) input.max = String(parameter.maximum);
  return input;
}

function parameterField(parameter) {
  const label = node('label', parameter.label);
  const help = node('span', parameter.help, 'detail');
  help.id = `parameter-help-${parameter.name}`;

  const control = parameterControl(parameter);
  control.name = `parameter.${parameter.name}`;
  control.dataset.parameter = parameter.name;
  control.value = String(parameter.default);
  control.setAttribute('aria-describedby', help.id);
  label.append(control, help);
  return label;
}

export function renderFields(container, algorithm) {
  container.replaceChildren(...algorithm.parameters.map(parameterField));
}
