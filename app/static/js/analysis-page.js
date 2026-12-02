/** Coordinate requests and keep old results from surviving a form change. */
import { fetchIndicators, fetchRelationship } from './api-client.js?v=5';
import { validateRelationship } from './analysis-model.js';
import { AnalysisView } from './analysis-view.js';

export class AnalysisPage {
  constructor(view, api = { fetchIndicators, fetchRelationship }) {
    this.view = view; this.api = api; this.pending = null;
  }

  async start() {
    try {
      const indicators = await this.api.fetchIndicators();
      if (indicators.length < 2) throw new Error('At least two stored indicators are needed.');
      this.view.renderFilters(indicators);
      this.view.bind({ submit: () => this.evaluate(), change: () => this.invalidate() });
      this.view.showStatus('Choose indicators and run the analysis.');
    } catch (error) { this.view.showStatus(`Could not load indicators: ${error.message}`, true); }
  }

  invalidate() {
    this.pending?.abort(); this.pending = null;
    this.view.setBusy(false); this.view.clearResults();
    this.view.showStatus('Settings changed. Run the analysis to see updated results.');
  }

  async evaluate() {
    this.pending?.abort(); this.pending = null;
    this.view.clearResults(); this.view.setBusy(false);
    let query;
    try { query = this.view.readQuery(); validateRelationship(query); }
    catch (error) { this.view.showStatus(error.message, true); return; }
    const request = new AbortController(); this.pending = request;
    this.view.setBusy(true); this.view.showStatus('Calculating country relationships…');
    try {
      const report = await this.api.fetchRelationship(query, request.signal);
      if (this.pending !== request) return;
      this.view.renderReport(report);
      this.view.showStatus(`${report.sample_size} countries analysed · ${query.first_year}–${query.last_year} · Both sexes`);
    } catch (error) {
      if (this.pending !== request || error.name === 'AbortError') return;
      this.view.clearResults(); this.view.showStatus(`Could not run the analysis: ${error.message}`, true);
    } finally {
      if (this.pending === request) { this.pending = null; this.view.setBusy(false); }
    }
  }
}

const root = typeof document === 'undefined' ? null : document.querySelector('#analysis-app');
if (root) new AnalysisPage(new AnalysisView(root)).start();
