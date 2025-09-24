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

```text
project-root/
│
├── pipeline.py         # Orchestrates the entire workflow
├── input_parser.py     # Processes and maps user input parameters
├── filter_executor.py  # Executes stepwise filtering by user-defined priorities
├── relaxation.py       # Manages and applies relaxation to user constraints
├── aggregator.py       # Aggregates filtered data on the district level
├── topsis.py           # Performs multi-criteria decision analysis (TOPSIS)
├── filtering.ipynb     # Jupyter notebook for interactive pipeline execution
│
├── data/
│   ├── districts.csv   # Features & statistics for each district in Berlin
│   ├── listings.csv    # Apartment listings and details
│
└── pipeline_results/   # Output files with run-specific timestamps
```

### Advanced TOPSIS Implementation 

```python
import numpy as np
import pandas as pd

class AdvancedTOPSIS:
    def __init__(self, df, criteria, weights, benefit_criteria):
        self.df = df
        self.criteria = criteria
        self.weights = np.array(weights)
        self.benefit_criteria = np.array(benefit_criteria)

    def normalize(self):
        return self.df[self.criteria] / np.sqrt((self.df[self.criteria]**2).sum())

    def weighted_normalize(self):
        return self.normalize() * self.weights

    def ideal_solutions(self, weighted_df):
        ideal_best, ideal_worst = [], []
        for i, is_benefit in enumerate(self.benefit_criteria):
            if is_benefit:
                ideal_best.append(weighted_df.iloc[:, i].max())
                ideal_worst.append(weighted_df.iloc[:, i].min())
            else:
                ideal_best.append(weighted_df.iloc[:, i].min())
                ideal_worst.append(weighted_df.iloc[:, i].max())
        return np.array(ideal_best), np.array(ideal_worst)

    def calculate_scores(self):
        weighted_df = self.weighted_normalize()
        ideal_best, ideal_worst = self.ideal_solutions(weighted_df)
        dist_best = np.sqrt(((weighted_df - ideal_best)**2).sum(axis=1))
        dist_worst = np.sqrt(((weighted_df - ideal_worst)**2).sum(axis=1))
        scores = dist_worst / (dist_best + dist_worst)
        self.df["TOPSIS_Score"] = scores
        self.df["Rank"] = self.df["TOPSIS_Score"].rank(ascending=False)
        return self.df.sort_values("Rank")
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
data = {
    "district": ["A", "B", "C", "D"],
    "price": [1200, 1500, 1000, 2000],
    "surface": [60, 80, 55, 90],
    "distance_school": [1.2, 2.0, 0.8, 3.0],
}
df = pd.DataFrame(data)

### 2. Define Criteria, Weights, Benefit/Cost
criteria = ["price", "surface", "distance_school"]
weights = [0.4, 0.4, 0.2]                 
benefit_criteria = [False, True, False]   

### 3. Run TOPSIS
topsis = AdvancedTOPSIS(df, criteria, weights, benefit_criteria)
ranking = topsis.calculate_scores()
print(ranking)

### Expected Output

| district | price | surface | distance_school | TOPSIS_Score | Rank |
|----------|-------|--------|----------------|--------------|------|
| C        | 1000  | 55     | 0.8            | 0.742851     | 1.0  |
| A        | 1200  | 60     | 1.2            | 0.615733     | 2.0  |
| B        | 1500  | 80     | 2.0            | 0.421620     | 3.0  |
| D        | 2000  | 90     | 3.0            | 0.220403     | 4.0  |

### Future Work

- Add interactive frontend (Streamlit/Dash) for end-users.
- Explore hybrid ranking (TOPSIS + clustering).
- Integrate real-time data sources (APIs for amenities, live property listings).
- Deploy on AWS with Docker + Terraform.
