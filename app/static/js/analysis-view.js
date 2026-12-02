/** HTML and Plotly presentation. The server supplies the complete figure. */
import { RELATIONSHIP_DEFAULTS, indicatorLabel, numberText, pValueText } from './analysis-model.js';

function node(tag, text, className = '') {
  const element = document.createElement(tag); element.textContent = text;
  if (className) element.className = className;
  return element;
}

function table(element, caption, headings, rows) {
  const head = document.createElement('thead'); const tr = document.createElement('tr');
  for (const label of headings) { const th = node('th', label); th.scope = 'col'; tr.append(th); }
  head.append(tr);
  const body = document.createElement('tbody');
  for (const values of rows) {
    const row = document.createElement('tr');
    for (const [index, value] of values.entries()) row.append(node(index ? 'td' : 'th', value, index ? 'numeric' : 'country-row'));
    row.firstChild.scope = 'row'; body.append(row);
  }
  element.replaceChildren(node('caption', caption), head, body);
}

export class AnalysisView {
  constructor(root) {
    this.root = root; this.form = root.querySelector('#analysis-form');
    this.results = root.querySelector('#analysis-results');
    this.status = root.querySelector('#analysis-status');
    this.chart = root.querySelector('#relationship-chart'); this.chartVersion = 0;
  }

  renderFilters(indicators) {
    for (const [name, id] of [['x_code', 'analysis-x'], ['y_code', 'analysis-y'], ['control_code', 'analysis-control']]) {
      const select = this.root.querySelector(`#${id}`);
      const options = indicators.map(item => {
        const option = node('option', item.name); option.value = item.code; return option;
      });
      if (name === 'control_code') { const none = node('option', 'No control indicator'); none.value = ''; options.unshift(none); }
      select.replaceChildren(...options);
      const preferred = RELATIONSHIP_DEFAULTS[name];
      select.value = indicators.some(item => item.code === preferred) ? preferred : (name === 'control_code' ? '' : indicators[name === 'x_code' ? 0 : 1].code);
      select.disabled = false;
    }
    this.form.querySelector('button').disabled = false;
  }

  bind({ submit, change }) {
    this.form.addEventListener('submit', event => { event.preventDefault(); submit(); });
    this.form.addEventListener('input', change); this.form.addEventListener('change', change);
  }

  readQuery() {
    const values = new FormData(this.form);
    return { x_code: values.get('x_code'), y_code: values.get('y_code'), control_code: values.get('control_code'),
      first_year: Number(values.get('first_year')), last_year: Number(values.get('last_year')) };
  }

  setBusy(busy) { this.form.setAttribute('aria-busy', String(busy)); }
  showStatus(message, isError = false) { this.status.textContent = message; this.status.classList.toggle('status-failed', isError); }

  clearResults() {
    this.chartVersion++; this.results.hidden = true;
    if (globalThis.Plotly) globalThis.Plotly.purge(this.chart);
  }

  renderReport(report) {
    this.results.hidden = false;
    const labels = [indicatorLabel(report.x_indicator, report.log10_codes), indicatorLabel(report.y_indicator, report.log10_codes)];
    this.root.querySelector('#analysis-sample').textContent = `${report.sample_size} countries`;
    this.root.querySelector('#analysis-context').textContent = `x: ${labels[0]} · y: ${labels[1]}${report.control_indicator ? ` · Control: ${indicatorLabel(report.control_indicator, report.log10_codes)}` : ''}`;
    const simple = report.simple_regression; const adjusted = report.adjusted_regression;
    const rows = [
      ['Pearson r', numberText(report.pearson.value), '—', pValueText(report.pearson.p_value), '—'],
      ['Spearman ρ', numberText(report.spearman.value), '—', pValueText(report.spearman.p_value), '—'],
      ['Simple regression slope', numberText(simple.slope), `${numberText(simple.ci_low)} to ${numberText(simple.ci_high)}`, pValueText(simple.p_value), numberText(simple.r_squared)],
    ];
    if (adjusted) rows.push(['Adjusted regression slope', numberText(adjusted.slope), `${numberText(adjusted.ci_low)} to ${numberText(adjusted.ci_high)}`, pValueText(adjusted.p_value), numberText(adjusted.r_squared)]);
    table(this.root.querySelector('#relationship-statistics'), 'Correlations and ordinary least squares regressions, using the same included countries.', ['Measure', 'Estimate', '95% slope interval', 'p-value', 'Model R²'], rows);
    const headings = ['Country', 'x value', 'y value'];
    if (report.control_indicator) headings.push('Control value');
    headings.push('Years available (x / y' + (report.control_indicator ? ' / control)' : ')'));
    const totalYears = report.query.last_year - report.query.first_year + 1;
    table(this.root.querySelector('#relationship-countries'), `Period ${report.query.first_year}–${report.query.last_year}. Values use the scales described above. Coverage counts available years out of ${totalYears}.`, headings,
      report.points.map(point => {
        const values = [point.country_name, numberText(point.x), numberText(point.y)];
        if (report.control_indicator) values.push(numberText(point.control));
        values.push([point.x_available_years, point.y_available_years, ...(report.control_indicator ? [point.control_available_years] : [])].join(' / '));
        return values;
      }));
    this.root.querySelector('#analysis-exclusions').hidden = !report.excluded.length;
    this.root.querySelector('#analysis-exclusion-summary').textContent = `${report.excluded.length} countries excluded`;
    this.root.querySelector('#analysis-exclusion-list').replaceChildren(...report.excluded.map(item => node('li', `${item.country_name}: ${item.reason}`)));
    this.renderFigure(report.figure);
  }

  async renderFigure(figure) {
    const version = ++this.chartVersion;
    const notice = this.root.querySelector('#analysis-chart-notice');
    try {
      if (!globalThis.Plotly || !figure) throw new Error('Figure unavailable');
      this.chart.hidden = false; notice.hidden = true;
      await globalThis.Plotly.react(this.chart, figure.data, figure.layout, { responsive: true, displaylogo: false });
    } catch {
      if (version !== this.chartVersion) return;
      this.chart.hidden = true; notice.hidden = false;
    }
  }
}
