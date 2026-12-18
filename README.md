# S&P 500 Peer Intelligence

[Live website](https://azalea.zichaozhang.com/) · [Research report](docs/report.pdf) · [Poster](docs/poster.pdf)

Find comparable companies from SEC filings. Try Amazon, then switch between cloud computing and online retail to see how the peer group changes.

![Research poster](docs/poster.png)

## Run the website

From the repository root, run `python3 -m http.server 8080 --bind 127.0.0.1 --directory web/public` and visit <http://127.0.0.1:8080/>. A modern browser reads the prepared snapshots directly. No API keys are needed.

## Methods

- [Business peer ranking](src/coverage/business/fit.py) combines text similarity, financial features and a LightGBM classifier. [Hybrid ranking](src/coverage/upgrade/release.py) balances earlier disclosures and newly retrieved candidates.
- [Topic-specific retrieval](src/models/theme_model.py) ranks companies for a business line. ETF co-holdings measure shared themes.
- [Financial benchmarking](src/models/towers.py) learns compensation peer groups for operating margin comparisons.

The S&P 500 motivated the project. Search covers a broader universe of US filers. The business evaluation is retrospective, with partial follow-up for 2026. The report details each task, baseline and evaluation sample.

The research scripts illustrate the original cluster workflows. They require additional data and an HPC environment. Private training records, model checkpoints and internal artifacts are excluded. The website runs independently of the training pipeline.

NYU Center for Data Science capstone team project. This student research does not represent a credit rating or the views of S&P Global Ratings.
