/** Coordinate evaluations. A cancelled request never becomes a recorded run. */
import { fetchAlgorithms, evaluateClassification } from './api-client.js?v=5';
import { RunHistory, validateClassification } from './classification-model.js?v=5.1';
import { ClassificationView } from './classification-view.js?v=5.1';

export class ClassificationPage {
  constructor(view, api = { fetchAlgorithms, evaluateClassification }) {
    this.view = view; this.api = api; this.algorithms = []; this.pending = null; this.history = new RunHistory();
  }

  async start() {
    try {
      this.algorithms = await this.api.fetchAlgorithms();
      if (!this.algorithms.length) throw new Error('No algorithms are available.');
      this.view.renderAlgorithms(this.algorithms);
      this.chooseAlgorithm();
      this.view.bind({ submit: () => this.evaluate(), change: () => this.invalidate(),
        algorithm: () => this.chooseAlgorithm(), selectRun: (id, selected) => {
          this.history.select(id, selected); this.view.renderHistory(this.history.runs);
        }, clearHistory: () => { this.history.clear(); this.view.renderHistory(this.history.runs); } });
      this.view.showStatus('Run the majority baseline first, then compare an algorithm.');
    } catch (error) { this.view.showStatus(`Could not load algorithms: ${error.message}`, true); }
  }

  chooseAlgorithm() {
    this.invalidate();
    const algorithm = this.algorithms.find(item => item.name === this.view.algorithmName());
    if (algorithm) this.view.renderParameters(algorithm);
  }

  invalidate() {
    this.pending?.abort(); this.pending = null;
    this.view.setBusy(false); this.view.clearResults(); this.view.updateValidation();
    this.view.showStatus('Settings changed. Evaluate the model to see updated results.');
  }

  async evaluate() {
    this.pending?.abort(); this.pending = null;
    this.view.clearResults(); this.view.setBusy(false);
    let query;
    try {
      const algorithm = this.algorithms.find(item => item.name === this.view.algorithmName());
      query = this.view.readQuery(algorithm); validateClassification(query, algorithm);
    } catch (error) { this.view.showStatus(error.message, true); return; }
    const request = new AbortController(); this.pending = request;
    this.view.setBusy(true); this.view.showStatus('Evaluating the model on held-out countries…');
    try {
      const report = await this.api.evaluateClassification(query, request.signal);
      if (this.pending !== request) return;
      const id = this.history.add(report);
      this.view.renderReport(report, id); this.view.renderHistory(this.history.runs);
      this.view.showStatus(`Run ${id} complete · ${report.evaluated_count} of ${report.sample_count} countries evaluated`);
    } catch (error) {
      if (this.pending !== request || error.name === 'AbortError') return;
      this.view.clearResults(); this.view.showStatus(`Could not evaluate the model: ${error.message}`, true);
    } finally {
      if (this.pending === request) { this.pending = null; this.view.setBusy(false); }
    }
  }
}

const root = typeof document === 'undefined' ? null : document.querySelector('#classification-app');
if (root) new ClassificationPage(new ClassificationView(root)).start();
