

# **Persona Specification: The Cultural Tourist** 

## **1\. Persona Profile**

* **Primary Goal**: Discovery of Berlin’s heritage and arts with high accessibility via public infrastructure.  
* **Behavioral Pattern**: High concentration in neighborhoods with a high density of points of interest (POIs) and low reliance on private transport.  
* **Key Decision Drivers**: Proximity to Museums, Galleries, and ease of Transit connectivity.  
* **Selection Logic**: Prefers "Cultural Balance"—neighborhoods that are both Dense (high volume of POIs) and Diverse (a healthy mix of museums and galleries rather than just one type).

## **2\. Weighted Metric Model**

The final norm\_tourist\_score is a weighted aggregation of the following normalized features, utilizing a diversity multiplier.

| Feature Weight | Metric Name | Intent | Logic |
| :---- | :---- | :---- | :---- |
| **40% (High)** | norm\_museum\_score | Core Activity | Density of museums per km². |
| **20% (Med)** | norm\_gallery\_score | Secondary Activity | Density of art galleries per km². |
| **20% (Med)** | norm\_transit\_score | Accessibility | Total U/S-Bahn and Bus stops per km². |
| **20% (Med)** | diversity\_index | Cultural Mix | Shannon Entropy of venue types (Museums vs. Galleries). |

## 

## **3\. Data Schema & Engineering Requirements**

### **Source Tables**

The Persona Engine must pull from the following verified database layers:

* museums (Point)  
* galleries (Point)  
* public\_transport\_stops (Point)  
* berlin\_lor\_boundaries (Polygon)

### **Spatial Logic**

* **Projection**: Must be calculated in EPSG:3035 to ensure density (\_per\_km2) calculations reflect true ground area in Berlin.  
* **Join Predicate**: contains — Ensures a museum on a neighborhood border is only counted once to prevent skewed analytics.

## **4\. Normalization & Scoring Strategy**

To ensure the Tourist score remains between 0.0 and 1.0 while rewarding variety, we apply a two-stage calculation:

**Step 1: Weighted Density Sum ($x$)**

$$x \= (0.4 \\cdot \\text{museum\\\_dens}) \+ (0.2 \\cdot \\text{gallery\\\_dens}) \+ (0.2 \\cdot \\text{transit\\\_dens})$$

**Step 2: Hybrid Diversity Multiplier ($z$)**

We apply Min-Max scaling to the weighted sum and then amplify it by the neighborhood's diversity:

$$z \= \\text{MinMax}(x) \\cdot (1 \+ \\text{diversity\\\_index})$$  
*Where the Diversity Index acts as a multiplier: A neighborhood with a 50/50 mix of museums and galleries scores higher than a neighborhood with the same density that only contains one type of venue.*

## **5\. Sample "Ideal" Neighborhood Profile**

An ideal neighborhood for the Tourist Persona exhibits:

* **High Density**: \> 5 Museums/km².  
* **Infrastructure:** \> 10 Transit stops/km².  
* **Efficiency**: A high Shannon Entropy score indicating a diverse cultural landscape (e.g., Museum Island or Mitte-Süd).

