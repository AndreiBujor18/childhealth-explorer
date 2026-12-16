# ChildHealth Explorer

**Childhood Vaccination, Socioeconomic Conditions, and Under-Five Mortality**

How does under-five mortality vary across countries with different vaccination coverage, income and access to basic services? ChildHealth Explorer helps students and analysts explore that question, then test how well a model predicts an outcome it has not seen.

A country with lower mortality today may also have had a lower starting rate. That is why the project looks separately at the mortality **level**, the **percentage reduction** over time and the **rate one year ahead**.

## What we want to find out

| Question | How we investigate it | What one example represents |
|---|---|---|
| Do countries with higher measles vaccination coverage tend to have lower mortality? | Compare 2015–2019 averages. Fit a regression with vaccination alone, then account for GDP per person. | One country with complete averages |
| Can earlier conditions help identify countries where mortality later fell by at least 50%? | Use 2000–2004 vaccination, income and health spending to classify the change by 2015–2019. Compare KNN and SVM with the majority class. | One country held out for testing |
| Can a model forecast next year's rate more accurately than repeating the latest value? | Compare a random forest with the last observed rate. Test on 2023 before fitting the model for 2024. | One country in one target year |

## What the application does

1. **Observations and Period averages** let users filter by country and year, inspect available data and compare changes over time. Missing values remain gaps.
2. **Analysis** displays a point for each country, regression lines and uncertainty estimates.
3. **Classification** compares predictions with observed classes and shows which countries the models missed.
4. **Forecast** displays observed rates, the next prediction and errors on a held-out year. The optional SHAP explanation shows how each earlier rate contributed to the forest prediction.

## Data and limits

The pilot contains **4,309 public observations from 20 countries, 2000–2023**, with both sexes combined. UNICEF supplies vaccination coverage. The World Bank supplies mortality, income, health spending, drinking water and sanitation. WHO and Our World in Data provide additional mortality series for comparison. Models use one mortality source to avoid counting the same estimates more than once.

Under-five mortality is expressed per 1,000 live births. Vaccination coverage is a percentage. Country averages cannot establish individual risk or prove that one factor caused a change. The small pilot and a single forecast test year limit how far the results generalise.

## Where to go next

- [Show the interface tests and explain the algorithms](testing.md)
- [Read the statistical and classification results](lab5_results.md) or [compare the five forecasts](lab6_results.md)
- [Run the application](../README.md#run-the-application) or [follow the data through the application](architecture.md)
