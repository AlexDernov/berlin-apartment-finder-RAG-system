# Berlin Recommender System

## Overview  
This project implements a **recommender system for real estate listings** with a focus on **multi-criteria decision making (MCDM)** techniques and **user-driven filtering**.  
The goal is to provide a transparent, flexible, and data-driven approach to ranking properties and districts based on user preferences.

---

## Project Timeline 

- **Phase 1: Filtering Techniques**  
  - Explored content-based, clustering-based, evaluation-based, and hybrid filtering.  
  - Used fabricated datasets for testing and validation.

- **Phase 2: Cold Start Challenge**  
  - Assumed user inputs for filters (price, rooms, surface, amenities).  
  - Built manual filtering functions to simulate queries.    

- **Phase 3: Ranking Research**  
  - Compared AHP, PROMETHEE, and TOPSIS methods.  
  - Chose **TOPSIS** for its simplicity, scalability, and interpretability.  

- **Phase 4: Aggregation Strategy**  
  - Applied **aggregation at the district level**, focusing on metrics such as average price and amenities.  
  - For **listing-level data**, aggregation was not performed globally — it was handled only **within the algorithm level** during ranking.  

- **Phase 5: Listing and District Level Features**  
  - Added **listing-level features** such as distances to schools, hospitals, green spaces, and other amenities.  
  - District-level features included aggregated price and amenities.  
  - Integrated these features as ranking criteria in the TOPSIS model.  
  
- **Phase 6: Advanced TOPSIS Implementation**  
  - Built a reusable class for flexible cost/benefit handling.  
  - Integrated relaxation and alternative rankings for user scenarios.  

---

## Project Journey  

### 1. Initial Phase – Cold Start Challenge  
- Did not know the exact form of **user input**.  
- Started by **assuming user inputs** and manually applying filters on parameters like:  
  - `price`  
  - `number_of_rooms`  
  - `surface_m2`  
  - proximity to amenities (`nearest_hospital_name`, `nearest_dist_school_km`, etc.).  
- Built **manual filtering functions** to simulate realistic queries.

---

### 2. Research on Filtering Techniques  

- **Content-based filtering**: Uses item attributes (price, rooms, amenities). Works without other users’ data.  
- **Clustering-based filtering**: Groups listings or districts into clusters. Helps identify similar neighborhoods or housing types.  
- **Evaluation-based filtering**: Applies strict rules. Example: "Price <= 1500 AND surface >= 60m²".  
- **Hybrid filtering**: Combines multiple approaches. Example: strict filters + clustering + ranking.  

#### Fabricated Data Testing  
- Generated datasets to prototype filtering logic.  
- Tested clustering and hybrid methods.  
- Validated relaxation (±10% price, ±0.5 rooms).

---

### 3. Research Phase – Ranking Methods  

- **AHP (Analytic Hierarchy Process)**: Strong for pairwise comparisons, requires heavy user input.  
- **PROMETHEE**: Rich preference modeling, computationally heavy.  
- **TOPSIS (Technique for Order Preference by Similarity to Ideal Solution)** ✅  
  - Easy to explain (“closest to ideal, farthest from worst”).  
  - Efficient for large datasets.  
  - Works for **listing-level** and **district-level** aggregation.  

---

### 4. Aggregation Strategy  

- **Listing-level ranking**: Applied directly to properties. Attributes: price, surface, rooms, distances, amenities.  
- **District-level ranking**: Aggregated metrics (avg no. of rooms, amenities) and ranked using TOPSIS.  

---

### 5. Distance Calculations  
- Distance to nearest school, kindergarten, green space, pools, hospitals.  
- Count of amenities within a fixed radius.  
- Used as **ranking criteria** in TOPSIS.  

---

## Installation, Setup & Project Structure

Follow these steps to set up and understand the project locally:

```bash
# 1. Clone the repository
git clone https://github.com/<your-username>/<your-repo>.git
cd <your-repo>

# 2. (Optional) Create a virtual environment
python -m venv venv
source venv/bin/activate   # On macOS/Linux
venv\Scripts\activate      # On Windows

# 3. Install dependencies
pip install -r requirements.txt

# 4. Run the data pipeline
python pipeline.py
```

## Project Structure
```
berlin_recommender_system/
data_preparation/ # Data preprocessing and preparation
├── notebooks/ # Jupyter notebooks for data exploration
│ ├── db_script.ipynb
│ ├── distance.ipynb
│ ├── distances_banks_hospitals_transport.ipynb
│ ├── district_agg_table.ipynb
│ ├── feature_engg_nearest_amenities_long_term_listings.ipynb
│ └── venue_distance.ipynb
├── processed_data/ # Cleaned & aggregated datasets
│ ├── district_level_aggregated_data.csv
│ └── long_term_listings_features.csv
├── raw_data/ # Raw input datasets
│ ├── banks.csv
│ ├── bus_tram_stops.csv
│ ├── dental_offices.csv
│ ├── hospitals.csv
│ ├── kindergartens.csv
│ ├── parks.csv
│ ├── playgrounds.csv
│ ├── pools.csv
│ ├── schools.csv
│ ├── universities.csv
│ └── venues.csv
└── readme.md # Documentation for data preparation

research/ # Research notebooks and MCDM methods
├── notebooks_scripts/ # Supporting scripts for research
├── TOPSIS.ipynb
├── TOPSIS_test.py
├── TOPSIS_test_validator.py
├── ahp.ipynb
├── content_based_ranking.ipynb
├── filtering_district_level.ipynb
├── filtering_listings_level.ipynb
├── parameter_priority_value.ipynb
├── promethee.ipynb
├── real_estate_recommender_systems_research_2024.md
└── research_MCDM.md

script/classes/ # Core pipeline implementation
├── images/ # Visualizations & diagrams
│ ├── block_diagram.png
│ ├── relaxation_diagram.png
│ └── topsis_diagram.png
└── pipeline_results/ # Pipeline outputs (CSVs, logs, notebooks)
├── aggregator.py
├── district_level_aggregated_data.csv
├── filter_executor.py
├── input_parser.py
├── long_term_listings_features.csv
├── pipeline.py
├── pipeline_demo.ipynb
├── pipeline_demo_with_dashboard.ipynb
├── readme.md
├── relaxation.py
└── topsis.py

├── readme.md # Main project documentation
├── requirements.txt # Python dependencies
```

### Flowchart (Mermaid syntax)

```mermaid
flowchart TD
    A[User Input] --> B[Value Filtering Class]

    %% Branch 1: Listings Filters
    B --> C[Filter DF Class<br>output: original_filtered_df]
    C --> D[Aggregation Class<br>original result]
    D --> E[Merged with District DF]
    E --> F[user_df ready for algo]

    %% Branch 2: Relaxation path
    B --> G[Relaxation Class<br>alternative_filtered_df]
    G --> H[Aggregation Class<br>for alternative result]
    H --> I[Merge with District DF]
    I --> J[alternative_user_df for algo]

    %% Branch 3: District Features
    B --> K[Extract District Columns]
    K --> D
    K --> H

    %% Algo Path
    F --> L[TOPSIS Class]
    J --> L

    %% Output
    L --> M["Output TOPSIS:<br>original ranking (districts, rank, features)<br>+ alternative ranking (districts, rank, features)<br>+ message for relaxed features"]
```

### --- Usage Example ---
### 1. Prepare Dataset
user_input = [
    {"priority": 1, "parameter": "price_euro", "value": 1300, "operator": "<="},
    
    {"priority": 2, "parameter": "number_of_rooms", "value": 3, "operator": "<="},
    
    {"priority": 3, "parameter": "surface_m2", "value": 60, "operator": "<="},
    
    {"priority": 1, "parameter": "graffiti_vandalism_cases_count", "value": 0, "operator": "<="}  # District feature
]

### 2. Define Criteria, Weights, Benefit/Cost
criteria = ["price_euro", "surface_m2", "distance_school"]
weights = [0.4, 0.4, 0.2]                 
benefit_criteria = [False, True, False]   

### 3. Run TOPSIS
topsis = AdvancedTOPSIS(df, criteria, weights, benefit_criteria)
ranking = topsis.calculate_scores()
print(ranking)

### Expected Output

| district | price_euro | surface_m2 | distance_school | TOPSIS_Score | Rank |
|----------|-------|--------|----------------|--------------|------|
| C        | 1000  | 55     | 0.8            | 0.742851     | 1.0  |
| A        | 1200  | 60     | 1.2            | 0.615733     | 2.0  |
| B        | 1500  | 80     | 2.0            | 0.421620     | 3.0  |
| D        | 2000  | 90     | 3.0            | 0.220403     | 4.0  |

## Visualization

### Original Filters Dashboard
![Original Filters Dashboard](./images/scenario_1_standard_user_input_original_dashboard_20250924_122651.png)

### Relaxed Filters Dashboard
![Relaxed Filters Dashboard](./images/scenario_2_edge_case_-_very_low_price_relaxed_dashboard_20250924_122654.png)

### Edgecase Filters Dashboard
![Edgecase Filters Dashboard](./images/scenario_2_edge_case_-_very_low_price_original_dashboard_20250924_122654.png)

### Future Work

- Add interactive frontend (Streamlit/Dash) for end-users.
- Explore hybrid ranking (TOPSIS + clustering).
- Integrate real-time data sources (APIs for amenities, live property listings).
- Deploy on AWS with Docker + Terraform.

### Team Members  
- **Mariia Alekseichyk** – [LinkedIn](https://www.linkedin.com/in/mariia-alekseichyk/) 
- **Jyoti Tidke** – [LinkedIn](https://www.linkedin.com/in/jyotitidke)
- **Svitlana Kovalivska, Ph.D.** – [LinkedIn](https://www.linkedin.com/in/svitlana-kovalivska)  
- **Sumi Dhakal** – [LinkedIn](https://www.linkedin.com/in/sumi-dhakal/) 
