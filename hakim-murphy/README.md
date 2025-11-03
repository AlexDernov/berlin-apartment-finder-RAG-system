# hakim-murphy Directory

This directory contains scripts, data, and notebooks for the Berlin layered recommender system project.

## Structure

- **data/**
  - `synthetic_queries_berlin.csv`, `merged_user_queries.csv`, `berlin_districts_canonical.csv`: Input data.
  - **outputs/**: All generated outputs (CSV, JSON, JSONL) from parsing and scoring.
- **notebooks/**
  - Jupyter notebooks for parsing, feature extraction, clustering, and correlation analysis.
- **scripts/**
  - `nlp_rules.py`: Regex and logic for parsing free-text queries.
  - `parse_to_json.py`: Converts parsed features to recommender-ready JSON/JSONL.
  - `map_districts.py`: Maps queries to districts.
  - `api.py`: FastAPI endpoint for parsing.
- **README.md**: This file.

## Workflow

1. **Data Loading**: Load user queries and canonical district data from CSV.
2. **NLP Parsing**: Use `nlp_rules.py` for rules-based extraction (budget, rooms, mode, etc.).
3. **(Optional) ML Intents**: T5 (intent classification) and SBERT (semantic tags) can be used for richer parsing.
4. **Priority Mapping**: Use `parse_to_json.py` to convert parsed features to a list of priority dicts for the recommender.
5. **Output**: All outputs are saved in `data/outputs/` as CSV, JSON, and JSONL (priority-only JSONL for recommender input).
6. **Analysis**: Notebooks provide clustering, correlation, and feature importance analysis.

## Output Example

- `parsed_queries_hybrid.csv`, `parsed_queries_hybrid.json`, `parsed_queries_hybrid.jsonl`
- `t5_test_thofa.csv`, `t5_test_thofa.json`, `t5_test_thofa.jsonl`
- All outputs are in `data/outputs/`

## Getting Started

- Install required Python packages (see project root for environment setup).
- Run notebooks in `notebooks/` to parse and analyze data.
- Use scripts in `scripts/` for batch processing or API serving.

## Contact

For questions or contributions, contact Hakim Murphy or the project maintainers.