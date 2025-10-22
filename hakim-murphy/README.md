# hakim-murphy Directory

This directory contains scripts, data, and notebooks for the Berlin layered recommender system project. The main goals and recent work include:

- Parsing user queries and extracting structured features for recommender input
- Integrating T5 zero-shot intent classification (Hugging Face transformers)
- Mapping parsed features to a priority/parameter/value/operator format for recommender logic
- Exporting results in CSV, JSON, and JSONL formats, including correct priority field formatting
- Added support for priority-only JSONL outputs for recommender integration
- Improved notebook code to ensure outputs match recommender requirements (priority lists only, no extra fields)
- Debugging and fixing DataFrame index errors in output generation

## Structure

- **data/**
  - Contains CSV files with synthetic and merged user queries, canonical district data, and outputs.
- **notebooks/**
  - Jupyter notebooks for interactive data exploration, NLP parsing, and feature extraction.
- **scripts/**
  - Python scripts for scoring, NLP rules, and utility functions.
    - `content_score_v0.py`: Scores Berlin districts based on user queries and extracted features.
    - `nlp_rules.py`: Contains regex and logic for parsing free-text queries into structured data.
- **README.md**
  - This file.


## Workflow

1. **Data Loading**: Load user queries and canonical district data from CSV files.
2. **NLP Parsing**: Use `nlp_rules.py` to extract features (budget, travel time, mode, transit lines, district, etc.) from free-text queries.
3. **Intent Classification**: Use T5 model to classify query intent and add to output DataFrames.
4. **Priority Mapping**: Convert parsed features to recommender-ready priority/parameter/value/operator format using `parse_to_json.py`.
5. **Feature Extraction**: Normalize and join parsed features with original queries for downstream recommendation.
6. **Scoring & Recommendation**: Use scoring scripts to rank districts based on user preferences.
7. **Output**: Save parsed and scored results to CSV, JSON, and JSONL formats. JSONL outputs now support priority-only lists for direct recommender input, with no extra fields.
8. **Debugging & Error Fixes**: Addressed DataFrame index mismatches and improved output reliability.

## Advanced Analysis & Insights

The notebook `clustering_correlation_analysis.ipynb` provides:
- **Clustering & Dimensionality Reduction:** Groups Berlin districts by similarity using PCA, t-SNE, and UMAP, visualized with scatter plots and cluster maps.
- **Correlation Analysis:** Computes and visualizes pairwise feature correlations to identify independent and related features.
- **Feature Importance:** Uses tree-based models to rank features by their predictive power for cluster membership and outcomes like rent.
- **Visualization:** Includes heatmaps, scatter plots, and bar charts to communicate findings clearly.

### How This Supports the Recommender System
- Identifies which features (e.g., travel mode, price) most strongly differentiate districts and should be prioritized in recommendations.
- Reveals meaningful district groupings for more targeted or diverse recommendations.
- Provides interpretable visualizations and feature rankings to guide model design and stakeholder communication.
- Ensures recommendations are based on robust, data-driven insights.

## Getting Started

- Install required Python packages (see project root for environment setup).
- Run notebooks in `notebooks/` to explore and process data.
- Use scripts in `scripts/` for batch processing and scoring.

## Contact

For questions or contributions, contact Hakim Murphy or the project maintainers.