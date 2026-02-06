# **Persona Specification: The Urban Planner** 

## **1\. Persona Profile**

* **Primary Goal:** High quality of life through environmental accessibility, sustainable infrastructure, and spatial efficiency.  
* **Technical Pivot:** Due to the absence of land\_prices and regional\_statistics in the current data schema, this persona has been pivoted to **"Environmental Accessibility."**  
* **Key Decision Drivers:** Proximity to green spaces (Parks), public transit density, and land-use diversity.  
* **Selection Logic:** Prefers "Green Connectivity"—neighborhoods where residential areas are in close proximity to parks and are well-served by carbon-neutral transit options.

## **2\. Weighted Metric Model**

The final norm\_planner\_score is a weighted aggregation focused on spatial proximity and infrastructure density.

| Feature Weight | Metric Name | Intent | Logic |
| :---- | :---- | :---- | :---- |
| **60% (High)** | norm\_park\_score | **Quality of Life** | **Inverted Mean Distance** from LOR Centroid to Park edge. |
| **30% (Med)** | norm\_transit\_score | Sustainability | Density of U/S-Bahn and Bus stops per km². |
| **10% (Low)** | **diversity\_index** | **Urban Mix** | Variety of amenity types within the neighborhood. |

## **3\. Data Schema & Engineering Requirements**

### **Source Tables**

The Persona Engine must pull from the following verified database layers:

* parks\_green\_spaces (Polygon)  
* public\_transport\_stops (Point)  
* berlin\_lor\_boundaries (Polygon)

### **Spatial Logic**

* **Projection:** **EPSG:3035**. This is critical for the Centroid-to-Polygon distance calculation to ensure accuracy in meters.  
* **Proximity Logic:** Uses the **Centroid** of the LOR (neighborhood) to calculate the distance to the nearest **Park edge**.  
* **Join Predicate:** contains for point-based transit counts.

## **4\. Normalization & Scoring Strategy**

Since proximity is measured in meters, the raw values must be inverted so that a *lower* distance results in a *higher* suitability score.

**Step 1: Weighted Component Sum ($x$)**

$$x \= (0.60 \\cdot \\text{park\\\_proximity\\\_score}) \+ (0.30 \\cdot \\text{transit\\\_dens}) \+ (0.10 \\cdot \\text{diversity\\\_index})$$  
**Step 2: Min-Max Scaling ($z$)**

The combined value is scaled to ensure the final output is a standardized index:

$$z \= \\frac{x \- \\min(x)}{\\max(x) \- \\min(x)}$$  
*Note: The park\_proximity\_score is derived by inverting the raw avg\_dist\_to\_park\_m value prior to the weighted sum.*

## **5\. Sample "Ideal" Neighborhood Profile**

An ideal neighborhood for the Urban Planner Persona exhibits:

* **Immediate Green Access:** \< 300 meters from the neighborhood centroid to the nearest park.  
* **High Transit Frequency:** \> 12 Stops/km² to promote car-free living.  
* **Spatial Efficiency:** A balanced diversity index indicating that the area isn't a single-use zone.

