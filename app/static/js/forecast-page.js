import * as api from './api-client.js';
import { validateForecast } from './forecast-model.js';
import { ForecastView } from './forecast-view.js';

export class ForecastPage {
  constructor(view, client = api) {
    this.view = view;
    this.api = client;
    this.pendingRequest = null;
  }

  async start() {
    try {
      const [models, countries, indicators] = await Promise.all([
        this.api.fetchRegressors(),
        this.api.fetchCountries(),
        this.api.fetchIndicators(),
      ]);
      this.models = models;
      this.view.init(
        { models, countries, indicators },
        () => this.run(),
        modelChanged => this.reset(modelChanged),
      );
      this.reset(true);
    } catch (error) {
      this.view.status(error.message, true);
    }
  }

  reset(modelChanged = false) {
    this.pendingRequest?.abort();
    this.pendingRequest = null;
    this.view.clear();
    this.view.busy(false);
    if (modelChanged) {
      const selectedName = this.view.model();
      this.selectedModel = this.models.find(model => model.name === selectedName);
      this.view.parameters(this.selectedModel);
    }
    this.view.status('Run the forecast to evaluate these settings.');
  }

  async run() {
    this.reset();
    const request = new AbortController();
    this.pendingRequest = request;
    try {
      const query = this.view.query(this.selectedModel);
      validateForecast(query, this.selectedModel);
      this.view.busy(true);
      this.view.status('Testing the last year and fitting the forecast…');

      const report = await this.api.evaluateForecast(query, request.signal);
      // A newer request may already own the page, even if cancellation arrived too late.
      if (this.pendingRequest !== request) return;
      this.view.render(report, this.selectedModel.label);
      this.view.status('Forecast complete.');
    } catch (error) {
      if (this.pendingRequest !== request) return;
      this.view.clear();
      this.view.status(error.message, true);
    } finally {
      if (this.pendingRequest === request) {
        this.pendingRequest = null;
        this.view.busy(false);
      }
    }
  }
}

const root = globalThis.document?.querySelector('#forecast-app');
if (root) new ForecastPage(new ForecastView(root)).start();
