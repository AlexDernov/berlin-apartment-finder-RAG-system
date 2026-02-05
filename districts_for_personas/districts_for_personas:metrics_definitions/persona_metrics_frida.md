### **General Implementation & Engineering Specification**

### *This section defines the global logic for consolidating individual persona metrics into the Berlin Suitability Atlas.*

#### **1\. Spatial Logic & Projection**

### To ensure accurate physical density calculations, all spatial operations must be performed using EPSG:3035 (ETRS89-extended / LAEA Europe).

* ### Area Calculation: Geometry area is calculated in square meters ($m^2$) and must be converted to square kilometers ($km^2$) for the density denominator.

#### **2\. Aggregation Strategy (Robustness Clause)**

### To prevent schema drift and KeyErrors during normalization, the pipeline must account for neighborhoods with zero activity (the "Spaetis Issue").

* ### Requirement: Use the .unstack(fill\_value=0).reindex() pattern.

* ### Effect: If a neighborhood has zero museums, the pipeline must explicitly create a raw\_museum\_count column with a value of 0 rather than omitting the feature.

#### **3\. Feature Lineage & Naming Convention**

### Engineers must maintain the following naming lineage to allow for transparent data auditing:

* ### raw\_xxx\_count: The raw integer sum of points within the LOR.

* ### xxx\_per\_km2: Physical density (Count / Area).

* ### norm\_xxx\_per\_km2: Feature scaled from 0.0 to 1.0 using Min-Max scaling.

#### **4\. Special Calculation Handling**

* ### Infrastructure Diversity Index: Diversity is a "variety count." It is the sum of the boolean presence of required categories (e.g., if a neighborhood has a Museum OR a Gallery, it is a presence-based sum) before being normalized.

* ### Neutral Metrics: Specific attributes, such as land\_value\_eur\_sqm, are imported as static attributes. These are not to be divided by area, as they are already unit-normalized rates.

### 

### 

### 

### 

### **Metric Specification:**

| Metric Name | Description | Aggregation | Spatial Logic | Units | Notes |
| :---- | :---- | :---- | :---- | :---- | :---- |
| **raw\_...** | Raw Point Counts | Sum | Point-in-Polygon | Count | Museums, Galleries, Bars, Listings, Transit |
| **..\_per\_km2** | Density Metrics | Count / Area | Within LOR | count/km² | Normalized via Min-Max for scoring |
| **raw\_museum\_count** | Total Museums | Sum | Point-in-Polygon | Count | Verified via museums table |
| **museum\_per\_km2** | Museum Density | Count / Area | Within LOR | count/km² | Primary Tourist KPI |
| **norm\_museum\_score** | Normalized Density | Min-Max Scaled | N/A | 0.0 \- 1.0 | Final Score Component |
| **raw\_gallery\_count** | Total Galleries | Sum | Point-in-Polygon | Count | Source: galleries table |
| **gallery\_per\_km2** | Gallery Density | Count / Area | Within LOR | count/km² | Culturally significant area |
| **norm\_gallery\_score** | Normalized Density | Min-Max Scaled | N/A | 0.0 \- 1.0 | Cultural Signal |
| **raw\_bar\_count** | Total Bars/Pubs | Sum | Point-in-Polygon | Count | Backpacker Interest Point |
| **bar\_per\_km2** | Bar Density | Count / Area | Within LOR | count/km² | Nightlife proxy |
| **raw\_listing\_count** | Total Airbnbs | Sum | Point-in-Polygon | Count | Social demand proxy |
| **listing\_per\_km2** | Rental Density | Count / Area | Within LOR | count/km² | **Backpacker** key metric |
| **raw\_transit\_count** | Total Stops | Sum | Point-in-Polygon | Count | U/S/Bus/Tram |
| **transit\_per\_km2** | Transit Density | Count / Area | Within LOR | count/km² | Urban Planner accessibility |
| **avg\_dist\_to\_park\_m** | Mean Park Proximity | Mean | Centroid-to-Edge | Meters | Primary Urban Planner signal |
| **norm\_park\_score** | Proximity Index | Inverted Scale | N/A | 0.0 \- 1.0 | 1.0 \= Highest Proximity |
| **land\_value\_sqm** | Avg Land Price | Mean | LOR Join | EUR/m² | Economic stability marker |
| **norm\_XXX\_diversity\_count** | Category Mix | Shannon Entropy | Within LOR | 0.0 \- 1.0 | Measures the balance of venue types |

###  **The Hybrid Scoring Process (Persona Engine):**

To ensure neighborhoods are both active and balanced, we use a **Multiplicative Hybrid Model**. The final score is not just a sum of density, but is amplified by the diversity of the area.

### **Step A: Calculate Weighted Density ($D$)**

Sum the normalized densities based on the weights below:

* **Tourist:** $(0.4 \\cdot \\text{museum}) \+ (0.2 \\cdot \\text{gallery}) \+ (0.2 \\cdot \\text{transit})$  
* **Backpacker:** $$D \= $(0.40 \\cdot \\text{listing\\\_dens}) \+ (0.35 \\cdot \\text{bar\\\_dens}) \+ (0.25 \\cdot \\text{transit\\\_dens})$  
* **Urban Planner:** $(0.6 \\cdot \\text{park\\\_prox}) \+ (0.3 \\cdot \\text{transit}) \+ (0.1 \\cdot \\text{diversity})$

### **Step B: Apply Diversity Multiplier ($S$)**

The density score is then rewarded by the variety of amenities available:

$$\\text{Final Persona Score} \= D \\times (1 \+ \\text{diversity\\\_index})$$

### 

### **Spatial Integrity Rules**

**Coordinate Reference System (CRS):** All calculations are performed in **EPSG:3035**. Any upstream data in WGS84 (degrees) must be reprojected before the `_per_km2` calculation to ensure area precision in Berlin.  
**Point-in-Polygon Logic:** We strictly use the **`contains`** predicate. If a venue sits on a border (e.g., between Mitte and Kreuzberg), it is only assigned to the neighborhood that geographically contains the point coordinate.  
**Distance Units:** All raw distance metrics (like `avg_dist_to_park_m`) are stored in **Meters** to maintain consistency with the EPSG:3035 unit system.

