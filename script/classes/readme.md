***

# District Recommendation Pipeline

This repository contains a modular and reproducible pipeline for recommending and ranking Berlin districts based on user-defined preferences for apartment listings and district features. The entire system is implemented with Python scripts and a Jupyter notebook, all located in a single main folder for simplicity.

***

### Project Structure

**All files (modules and data) are in the main project folder:**

- `pipeline.py` — Orchestrates the entire workflow.
- `input_parser.py` — Processes and maps user input parameters.
- `filter_executor.py` — Executes stepwise filtering by user-defined priorities.
- `relaxation.py` — Manages and applies relaxation to user constraints when needed.
- `aggregator.py` — Aggregates filtered data on the district level and merges features.
- `topsis.py` — Performs multi-criteria decision analysis (TOPSIS) for ranking districts.
- `filtering.ipynb` — Jupyter notebook interface for entering user requirements and running the pipeline interactively.
- **Source CSV files:**
    - **district-level CSV:** Features and statistics for each district in Berlin.
    - **listing-level CSV:** All apartment listings and their details.
- `pipeline_results/` — Subfolder containing all pipeline output files, generated with run-specific timestamps.
- `images/` — Subfolder containing all diagrams.


***

### Flow Chart

![Block Diagram](images/block_diagram.png)

***

### Pipeline Data Flow

#### 1. **User Input Parsing** (`input_parser.py`)
   - User supplies multiple ranked filters on housing and district features (e.g., price, rooms, district crime rates).
   - Each input is mapped to either listing-level or district-level features according to source schema.

#### 2. **Filtering** (`filter_executor.py`)
   - Applies filters in sequential order of user-defined priority against the listing-level data.
   - If filtered results drop below a minimum threshold (e.g., fewer than 20 listings), proceeds to relaxation.

#### 3. **Constraint Relaxation** (`relaxation.py`)
   - Automatically and iteratively relaxes constraints until a sufficient number of listings remain or a preset level of relaxation is reached.

#### 4. **Data Aggregation** (`aggregator.py`)
   - Aggregates filtered apartment listings at the district level using mean or count aggregation as appropriate.
   - Merges resulting district summaries with selected district-level features from the district CSV.

#### 5. **Multi-Criteria Ranking** (`topsis.py`)
   - Applies the TOPSIS algorithm to score and rank districts using user-selected features.
   - Results in an ordered list of recommended districts.

#### 6. **Pipeline Control** (`pipeline.py`)
   - Orchestrates the complete execution: input parsing, filtering, relaxation, aggregation, and ranking.
   - Ensures all steps produce traceable and reproducible outputs.

#### 7. **Interactive Use** (`filtering.ipynb`)
   - Provides a notebook interface for iterative experimentation, allowing users to set preferences and explore results interactively.

***

### Data Sources

- **district-level CSV:**  
  Contains attributes, statistics, and features for each of Berlin’s districts (e.g., demographics, amenities, public safety).
- **listing-level CSV:**  
  Contains all raw apartment listings (e.g., price, size, number of rooms, location).

These two files are required in the main folder as the input sources for each pipeline run.

***

### Outputs

Each time the pipeline is executed, it writes output files to the `pipeline_results` subfolder. Every output file is suffixed with a unique timestamp to ensure run-to-run reproducibility and historical tracking:

- **aggregated_districts_<timestamp>.csv:**  
  Aggregated district-level results, with merged listing and district features, used as the basis for ranking.
- **topsis_ranking_<timestamp>.csv:**  
  TOPSIS-based ranking of districts with original filter constraints.
- **topsis_ranking_relaxed_<timestamp>.csv:**  
  TOPSIS-based ranking using relaxed constraints, when insufficient listings led to relaxation.
- **pipeline_summary_<timestamp>.txt:**  
  Detailed plain-text execution log and summary (riginal and filtered listings counts, district-level aggregation info, filter status, relaxation info, TOPSIS ranking results, dataframe shapes).
- *All files are created per run; existing data is never overwritten.*

***

### Using the Pipeline

1. Use the current `district-level CSV` and `listing-level CSV` files in the main project folder.
2. Use `filtering.ipynb` to define user preferences and launch pipeline execution.
3. Once finished, review all results in `pipeline_results/`, where each file corresponds to the exact execution, identified by timestamp.

***



### Notes

- Configuration, threshold, and ranking weights are easily adjustable in the respective Python files.
- The pipeline is suitable for both scripted and notebook-based execution, supporting reproducible and auditable recommendations.

***



## Feature Relaxation Algorithm Workflow

![Relaxation Workflow Diagram](images/relaxation_diagram.png)

```mermaid
graph TD
    A["Start<br/>User input criteria"] --> B["Filter Dataset<br/>Apply original filters"]
    B --> C{Sufficient Results?<br/>Count >= 20 threshold}
    C -->|Yes| D["Return Original<br/>No relaxation needed"]
    C -->|No| E["Apply Relaxation<br/>Start iterative process"]
    
    E --> F["Initialize Parameters<br/>5% step, 40 max iterations"]
    F --> G["Start Iteration<br/>Process ALL features together"]
    
    G --> H["Calculate Percent<br/>iteration × 5%"]
    H --> I["Apply to ALL Parameters<br/>Simultaneous relaxation"]
    
    I --> J{Check Operator<br/>For each parameter}
    J -->|less than| K["Increase Maximum<br/>Allow higher values"]
    J -->|greater than| L["Decrease Minimum<br/>Allow lower values"]
    J -->|equals| M["Create Range<br/>Expand around value"]
    
    K --> N["Filter with New Values<br/>Test ALL relaxed params"]
    L --> N
    M --> N
    
    N --> O{Target Reached?<br/>Count >= 20 listings}
    O -->|Yes| P["Success<br/>Generate summary"]
    O -->|No| Q{Max Iterations?<br/>Reached 40 tries}
    
    Q -->|No| R["Next Iteration<br/>Relax ALL features more"]
    Q -->|Yes| S["Best Effort<br/>Return what found"]
    
    R --> G
    P --> T["Return Results<br/>With explanation"]
    S --> T
    
    T --> U["End<br/>Relaxed criteria delivered"]
```


## Key Features:

### **Main Workflow:**
- **Initial Check**: Filter dataset with original user criteria
- **Decision Point**: If sufficient results → return immediately
- **Complex Relaxation**: Apply iterative relaxation to ALL parameters simultaneously

### **Iterative Complex Relaxation:**
- **5% Steps**: Gradually relax all parameters by 5% per iteration
- **Simultaneous Processing**: All parameters relaxed together (not individually)
- **Maximum 40 Iterations**: Up to 200% total relaxation
- **Operator-Aware**: Different relaxation logic based on operators

### **Parameter Relaxation Logic:**
- **<= / <**: Increase maximum values (weaken upper constraints)
- **>= / >**: Decrease minimum values (weaken lower constraints)  
- **==**: Create expanding range around exact values

### **Success Criteria:**
- **Target Reached**: Stop when listing count ≥ target_threshold
- **Automatic Summary**: Generate description of all applied changes
- **Fallback**: Return best effort if max iterations reached

### **Key Advantages:**
- **No Funnel Effect**: Handles multiple constraints effectively
- **Balanced Relaxation**: All parameters adjusted proportionally
- **Predictable Results**: Guaranteed to find sufficient listings (if possible)
- **User-Friendly**: Clear explanations of what was changed and why


## How Relaxation Works:

### **Input Example:**
```
price_euro <= 400
number_of_rooms >= 3
surface_m2 >= 50
```

### **Relaxation Steps:**
- **Iteration 1 (5%)**: price ≤ 420, rooms ≥ 2.85, surface ≥ 47.5
- **Iteration 2 (10%)**: price ≤ 440, rooms ≥ 2.7, surface ≥ 45
- **Continue until**: 20+ listings found

### **Result:**
- All parameters adjusted **simultaneously**
- **No funnel effect** (multiple constraints don't block each other)
- **Balanced compromise** between all user preferences


***


# TOPSIS Algorithm Workflow

![TOPSIS Workflow Diagram](images/topsis_diagram.png)

```mermaid
graph TD
    A["Start<br/>User preferences input"] --> B["Validate Input<br/>Check format & parameters"]
    B --> C{Valid Input?}
    C -->|No| D["Error<br/>Show message"]
    C -->|Yes| E["Prepare Matrix<br/>Extract user columns"]
    
    E --> F["Extract Parameters<br/>price, rooms, surface"]
    F --> G["Calculate Weights<br/>Convert priorities 1,2,3"]
    G --> H["Cost Benefit Types<br/>price=cost, rooms=benefit"]
    H --> I{Single District?}
    
    I -->|Yes| J["Return Single<br/>Score 100, Rank 1"]
    I -->|No| K["TOPSIS Steps<br/>5-step algorithm"]
    
    K --> L["Normalize<br/>Scale values 0-1"]
    L --> M["Apply Weights<br/>Multiply by priorities"]
    M --> N["Find Ideals<br/>Best and worst values"]
    N --> O["Calculate Distance<br/>Euclidean to ideals"]
    O --> P["Calculate Score<br/>Closeness coefficient"]
    
    P --> Q["Create DataFrame<br/>Districts with scores"]
    Q --> R["Sort by Score<br/>Highest to lowest"]
    R --> S["Add Rank<br/>1st, 2nd, 3rd place"]
    S --> T{Add Count?}
    
    T -->|Yes| U["Add Listings<br/>Number of apartments"]
    T -->|No| V{Confidence?}
    U --> V
    
    V -->|Yes| W["Apply Confidence<br/>Adjust by sqrt listings"]
    V -->|No| X{Details?}
    W --> Y["Rerank<br/>New order by confidence"]
    Y --> X
    
    X -->|Yes| Z["Add Values<br/>Show actual numbers"]
    X -->|No| AA["Final Results<br/>Complete ranking"]
    Z --> AA
    
    AA --> BB["End<br/>Ready for user"]
```

## Key Components:

### Input Processing:
- **Validate User Input**: Check format, parameters, operators, values, priorities
- **Prepare Decision Matrix**: Extract user-specified columns only
- **Calculate Weights**: Convert priorities to normalized weights
- **Determine Types**: Classify parameters as cost/benefit based on operators

### TOPSIS Algorithm Core:
1. **Normalize Matrix**: Vector or MinMax normalization
2. **Apply Weights**: Weight × Normalized values
3. **Calculate Ideal Solutions**: Best/worst values for cost/benefit criteria
4. **Calculate Distances**: Euclidean distance to ideal solutions
5. **Closeness Coefficient**: Relative proximity to positive ideal

### Output Processing:
- **Ranking**: Sort by TOPSIS scores
- **Confidence Weighting**: Adjust scores based on listings count (optional)
- **Details**: Add parameter values and analysis metadata (optional)

### Key Features:
- Uses **only user-specified parameters** (not all columns)
- **Priority-based weighting** system
- **Operator-aware** cost/benefit classification
- **Confidence weighting** based on data reliability
- Handles **single district** edge case
- **Comprehensive validation** and error handling



## TOPSIS Process Summary:

### **Step 1: Input Processing**
- Validate user parameters
- Extract only user-specified columns
- Calculate priority-based weights
- Determine cost/benefit types

### **Step 2: TOPSIS Algorithm**
1. **Normalize**: Scale all values 0-1
2. **Weight**: Multiply by user priorities  
3. **Ideals**: Find best/worst possible values
4. **Distance**: How far each district from ideal
5. **Score**: Relative closeness to best solution

### **Step 3: Output**
- Rank districts by TOPSIS score
- Optional: Apply confidence weighting
- Optional: Add detailed parameter values

### **Example Result:**
```
District    TOPSIS Score    Rank    Listings
11009009         100.0         1         12
11002002          93.5         2          8
11008008          90.1         3          5
```
