# hakim-murphy Directory

This directory contains scripts, data, and notebooks for the Berlin layered recommender system project. The main goal is to parse user queries, extract structured features, and recommend Berlin districts based on user preferences.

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
2. **NLP Parsing**: Use `nlp_rules.py` to extract features such as budget, travel time, mode, transit lines, and district from free-text queries.
3. **Feature Extraction**: Normalize and join parsed features with original queries for downstream recommendation.
4. **Scoring & Recommendation**: Use scoring scripts to rank districts based on user preferences.
5. **Output**: Save parsed and scored results to CSV and JSONL formats for further analysis or integration.

## Getting Started

- Install required Python packages (see project root for environment setup).
- Run notebooks in `notebooks/` to explore and process data.
- Use scripts in `scripts/` for batch processing and scoring.

## Contact

For questions or contributions, contact Hakim Murphy or the project maintainers.