# Comparative Analysis of Multi-Criteria Decision-Making (MCDM) Frameworks
## A Comprehensive Review of Algorithmic Structures, Normalization Paradigms, Practical Implementations, and Real-World Applications

Multi-Criteria Decision-Making (MCDM) represents a robust field of operations research designed to assist decision-makers in navigating complex scenarios where multiple, often conflicting, objectives must be evaluated simultaneously. In contemporary management and engineering contexts, the shift from single-objective optimization to multi-dimensional assessment has been driven by the increasing complexity of global supply chains, the necessity for sustainable resource management, and the rapid evolution of information technology. Decisions in these domains are rarely reducible to a single metric; rather, they require a nuanced synthesis of quantitative data—such as costs, technical specifications, and performance metrics—and qualitative expert judgments, including risk perceptions and strategic alignments.

The historical trajectory of MCDM methods can be viewed as a progression through four distinct evolutionary stages: the **Stone Age**, characterized by early additive models; the **Iron Age**, marked by the formalization of pairwise comparisons; the **Industrial Age**, which saw the proliferation of distance-based and outranking approaches; and the current **New Stage**, where classical algorithms are integrated with Artificial Intelligence (AI), Machine Learning (ML), and Fuzzy Logic to handle large-scale datasets and inherent human ambiguity. This analysis provides a documented summary of the five most influential MCDM methodologies—**Simple Additive Weighting (SAW)**, the **Analytic Hierarchy Process (AHP)**, the **Technique for Order of Preference by Similarity to Ideal Solution (TOPSIS)**, **VIseKriterijumska Optimizacija I Kompromisno Resenje (VIKOR)**, and **Elimination et Choix Traduisant la Realité (ELECTRE)**—covering their algorithmic mechanics, feature handling, real-world applications, and implementation constraints.

This report synthesizes findings on the applications and implementation complexities of these five classical MCDM methods, based on a systematic review of literature including works by Basílio et al., Bhole & Deshmukh, and Mardani et al.

### Theoretical Foundations of Multi-Criteria Decision Science
At its core, any MCDM problem consists of a finite set of alternatives evaluated against a set of criteria. These elements are structured into a **decision matrix**:
$$
X = [x_{ij}], \quad i = 1,2,\dots,m;\; j = 1,2,\dots,n
$$
where \( x_{ij} \) denotes the performance score of alternative \( A_i \) relative to criterion \( C_j \).

The ultimate goal is to derive a ranking or selection that reflects the decision-maker’s preferences, typically encoded as **weights**:
$$
W = (w_1, w_2, \dots, w_n), \quad \sum_{j=1}^{n} w_j = 1
$$

### Categories of MCDM Methods
| Methodological Category | Core Logic | Representative Methods |
|------------------------|-----------|------------------------|
| Scoring-Based | Weighted summation of criteria scores | SAW, WISP |
| Pairwise Comparison | Relative importance ratios between pairs | AHP, ANP |
| Distance-Based | Proximity to ideal or compromise solutions | TOPSIS, VIKOR |
| Outranking | Dominance relationships across alternatives | ELECTRE, PROMETHEE |
| Hybrid / Intelligent | Integration of multiple MCDM or AI tools | Fuzzy AHP–TOPSIS, AI-MCDM |

## Method Overviews, Real-World Applications, and Implementation Complexity

### Simple Additive Weighting (SAW): Mechanics and Application
Simple Additive Weighting (SAW), often referred to as the weighted summation method, is fundamentally the most transparent and intuitive of the MCDM techniques. Its prevalence in both academic research and practical decision support stems from its linear additive property, which assumes that the total value of an alternative is the sum of its performance across all criteria, adjusted by the respective importance weights.

#### Algorithmic Overview of SAW
Because criteria may be measured in different units, normalization to a uniform scale is required.

##### Classification of Criteria
- **Benefit criteria**: higher values are preferred
- **Cost criteria**: lower values are preferred

##### Normalization Process
For **benefit criteria**:
$$
r_{ij} = \frac{x_{ij}}{\max_i(x_{ij})}
$$
For **cost criteria**:
$$
r_{ij} = \frac{\min_i(x_{ij})}{x_{ij}}
$$

##### Weighted Summation
The preference value for alternative \( A_i \) is calculated as:
$$
V_i = \sum_{j=1}^{n} w_j \, r_{ij}
$$
Alternatives are ranked in descending order of \( V_i \).

#### Case Study: Café Recommendations in Lhokseumawe
SAW was applied to evaluate 30 cafés in Lhokseumawe City using data from 150 reviewers across six criteria.

| Criterion | Type | Weight | Logic / Sub-criteria |
|---------|------|--------|---------------------|
| Price | Cost | 0.25 | Lower price = higher score |
| Menu Variety | Benefit | 0.20 | Higher variety = higher score |
| Order Duration | Cost | 0.15 | Shorter waiting time prioritized |
| Service | Benefit | 0.20 | Higher service quality |
| Facilities | Benefit | 0.15 | Wi-Fi, comfort, parking |
| Discounts / Promotions | Benefit | 0.05 | Frequency and value of offers |

The results showed that accurate weight calibration significantly improves recommendation accuracy.

#### Real-World Examples/Domains
- Human Resources, Education, and E-Services.
- **CV. Syntax Corporation & CV. Lestari Indojaya:** Used for objective employee recruitment and performance ranking.
- **Academic Institutions:** Automated selection of scholarship recipients based on GPA and socio-economic criteria.
- **Tourism:** Evaluating the quality of destination websites and e-service portals.
- Manufacturing environments (supplier/material selection and decision problems in production), food industry product analysis, business sustainability analytics, and general operational decision support systems. Specific case studies include modified SAW applications in various manufacturing firms for multi-criteria problems (e.g., resource allocation and performance evaluation).

#### Pros, Cons, and Implementation Complexity (SAW)
**Advantages**
- Simple and intuitive
- Low computational cost
- Easy to explain to stakeholders

**Limitations**
- Assumes criteria independence
- Highly sensitive to weight assignment

**Implementation Complexity:** Very Low / Low  
**Maintenance Difficulty:** Minimal / Low  
**Technical Barrier:** Simple arithmetic; can be done in basic Excel.

### Analytic Hierarchy Process (AHP): Structuring Expert Judgment
The Analytic Hierarchy Process (AHP), developed by Thomas Saaty, is widely used for problems requiring qualitative expert judgment and hierarchical structuring. Unlike SAW, AHP derives weights systematically through pairwise comparisons.

#### Algorithmic Overview of AHP
##### Pairwise Comparison Matrix
$$
A =
\begin{bmatrix}
1 & a_{12} & \dots & a_{1n} \\
\frac{1}{a_{12}} & 1 & \dots & a_{2n} \\
\vdots & \vdots & \ddots & \vdots \\
\frac{1}{a_{1n}} & \frac{1}{a_{2n}} & \dots & 1
\end{bmatrix}
$$

##### Weight Derivation
Weights are obtained using the eigenvector or geometric mean method.

##### Consistency Check
$$
CI = \frac{\lambda_{\max} - n}{n - 1}
$$
$$
CR = \frac{CI}{RI}
$$
A judgment set is considered consistent if:
$$
CR < 0.1
$$

#### Feature Handling: Normalization and Fuzzy Extensions
Standard AHP performs normalization internally. Fuzzy AHP (FAHP) extends AHP by using linguistic variables mapped to fuzzy numbers to capture uncertainty in human judgment.

| Fuzzy Set Type | Implementation Effort | Complexity Drivers |
|---------------|----------------------|-------------------|
| Type-1 Fuzzy Sets | Low | Basic membership functions |
| Intuitionistic Fuzzy Sets | Moderate | Includes hesitation degree |
| Interval Type-2 Fuzzy Sets | High | Requires defuzzification |

#### Real-World Examples/Domains
- Strategic Planning, Aviation, and Renewable Energy.
- **Carglass Turkey:** Supplier selection.
- **Comcast:** Technical decision-making and buy-in for engineering choices.
- **Automotive industry in Brazil:** Resource allocation and supply chain.
- **US highway officials/bridge material selection:** Transportation infrastructure decisions.
- **ECNZ Northern Generation:** Energy project selection.
- **Global Airlines:** Primary method for evaluating in-flight service quality and cabin comfort.
- **Shanghai Chemicals:** Strategic resource allocation and long-term performance evaluation.
- **Consumer Tech:** Market analysts use it to rank smartphone/tablet models through expert pairwise comparisons of technical specs.

#### Implementation Complexity & Maintenance
**Implementation Complexity:** High  
**Maintenance Difficulty:** Difficult  
**Technical Barrier:** Requires Consistency Ratio (CR) checks; scales poorly with many options.

### Technique for Order of Preference by Similarity to Ideal Solution (TOPSIS)
TOPSIS ranks alternatives based on their distances from the Positive Ideal Solution (PIS) and the Negative Ideal Solution (NIS).

#### Algorithmic Overview of TOPSIS
##### Vector Normalization
$$
r_{ij} = \frac{x_{ij}}{\sqrt{\sum_{i=1}^{m} x_{ij}^2}}
$$

##### Weighted Normalized Matrix
$$
v_{ij} = w_j \cdot r_{ij}
$$

##### Ideal Solutions
$$
A^+ = \{ \max(v_{ij}) \}, \quad A^- = \{ \min(v_{ij}) \}
$$

##### Distance Measures
$$
D_i^+ = \sqrt{\sum_{j=1}^{n} (v_{ij} - A_j^+)^2}
$$
$$
D_i^- = \sqrt{\sum_{j=1}^{n} (v_{ij} - A_j^-)^2}
$$

##### Closeness Coefficient
$$
C_i = \frac{D_i^-}{D_i^+ + D_i^-}
$$

#### Real-World Examples/Domains
- Manufacturing, Hospitality, and Logistics.
- **Oil and gas industry:** Contractor bidding processes.
- **Automotive components manufacturing firms:** Supplier evaluation and supply chain decisions.
- **Aviation Industry:** Benchmarking the financial performance of airlines against industry "ideals."
- **Healthcare:** Ranking hospital service quality by measuring the distance between current performance and the "Positive Ideal" service standard.
- **Engineering:** Selection of blanking die materials and supply chain resilience strategies.

#### Implementation Complexity & Maintenance
**Implementation Complexity:** Moderate  
**Maintenance Difficulty:** Low to Moderate  
**Technical Barrier:** Requires vector normalization and Euclidean distance logic.

### VIseKriterijumska Optimizacija I Kompromisno Resenje (VIKOR)
VIKOR focuses on compromise solutions that maximize group utility while minimizing individual regret.

#### Algorithmic Overview of VIKOR
##### Best and Worst Values
$$
f_j^* = \max_i(f_{ij}), \quad f_j^- = \min_i(f_{ij})
$$

##### Utility and Regret Measures
$$
S_i = \sum_{j=1}^{n} w_j \frac{f_j^* - f_{ij}}{f_j^* - f_j^-}
$$
$$
R_i = \max_j \left[ w_j \frac{f_j^* - f_{ij}}{f_j^* - f_j^-} \right]
$$

##### VIKOR Index
$$
Q_i =
v \frac{S_i - S^*}{S^- - S^*}
+
(1 - v) \frac{R_i - R^*}{R^- - R^*}
$$
where \( v = 0.5 \) is commonly used.

#### Real-World Examples/Domains
- Sustainable Engineering and Supply Chain Management.
- **Renewable Energy:** Used in Spain and India to select energy projects that balance high cost (negative) with high environmental benefit (positive).
- **Lean Manufacturing:** Prioritizing tools like Poka-Yoke where criteria are conflicting and non-commensurable.
- **Logistics:** Ranking providers by balancing delivery speed (Utility) against risk of damage (Regret).
- **Automotive industry:** Supply chain partner/supplier selection and manufacturing system design.
- **Road freight companies:** Financial risk and performance evaluation of leading global firms.
- **Consulting firms:** Decision support.
- **IPO financial performance analysis** for firms.

#### Implementation Complexity & Maintenance
**Implementation Complexity:** Moderate/High  
**Maintenance Difficulty:** Moderate  
**Technical Barrier:** Sensitive to the "v" parameter (weight of strategy).

### Elimination et Choix Traduisant la Realité (ELECTRE)
ELECTRE is based on **outranking relations** using concordance and discordance indices.

#### Algorithmic Components
- Concordance index
- Discordance (veto) index
- Threshold-based outranking

Variants include ELECTRE I, ELECTRE III, and ELECTRE TRI.

#### Real-World Examples/Domains
- Banking, Urban Planning, and Agriculture.
- **Paris Metro:** Used to rank subway stations for renovation based on safety and passenger flow.
- **Corporate Finance:** Assessing target companies for acquisition where specific "veto" thresholds (e.g., debt levels) must not be exceeded.
- **Land Use:** Evaluating agricultural suitability where a lack of water acts as an automatic disqualifier (Veto).
- **ECNZ (Energy Company of New Zealand):** For project ranking and selection.
- **Construction project selection** (e.g., infrastructure decisions).
- **Environmental/policy evaluations** (e.g., hydropower plant scenarios).
- **Stock portfolio selection**, and global environmental planning (e.g., USGS-related case studies).

#### Implementation Complexity & Maintenance
**Implementation Complexity:** Very High  
**Maintenance Difficulty:** Extremely Difficult  
**Technical Barrier:** Requires defining complex concordance and veto thresholds.

### Key Insights on Complexity
- **The "Fuzzy" Trend:** Modern implementations often use "Fuzzy" versions (e.g., Fuzzy-AHP) to handle human subjectivity, which increases initial coding complexity but improves accuracy in service-based domains.
- **Hybridization:** Organizations often combine methods (AHP for weighting + TOPSIS for ranking) to mitigate the maintenance burden of AHP while retaining its logical rigor.
- **Scalability:** AHP is the most difficult to maintain as the number of alternatives grows, whereas TOPSIS and SAW handle large datasets with ease.

## References
- **Basílio, M. P., et al.** (2022). *Systematic review on multi criteria decision making methods application*. [Source Link](https://books.google.de/books?id=dHuQDwAAQBAJ)
- **Bhole, G. P., & Deshmukh, T.** (2018). *Multi Criteria Decision Making (MCDM) Methods and its applications*. Mechanical Engineering Department, Sant Gadge Baba Amravati University.
- **Mardani, A., et al.** (2015). *Application of multiple-criteria decision-making techniques and approaches to evaluating of service quality: a systematic review of the literature*. [Link to Article](https://www.tandfonline.com/doi/full/10.1080/1331677X.2015.1085143)
- A Comprehensive and Systematic Review of Multi-Criteria Decision ..., accessed February 2, 2026, https://dmap-journal.org/index.php/dmap/article/view/24
- (PDF) Multi-Criteria Decision Making: A Systematic Review, accessed February 2, 2026, https://www.researchgate.net/publication/355818299_Multi-Criteria_Decision_Making_A_Systematic_Review
- Implementation of the Simple Additive Weighting Algorithm for Café ..., accessed February 2, 2026, https://ijesty.org/index.php/ijesty/article/download/885/482
- A Comprehensive and Systematic Review of Multi-Criteria Decision-Making (MCDM) Methods to Solve Decision-Making Problems: Two Decades from 2004 to 2024 - ResearchGate, accessed February 2, 2026, https://www.researchgate.net/publication/388338310_A_Comprehensive_and_Systematic_Review_of_Multi-Criteria_Decision-Making_MCDM_Methods_to_Solve_Decision-Making_Problems_Two_Decades_from_2004_to_2024
- Multi-Criteria based Decision Model for Evaluation | Request PDF, accessed February 2, 2026, https://www.researchgate.net/publication/379152806_Multi-Criteria_based_Decision_Model_for_Evaluation
- Multi-Attribute Decision-Making Models | Request PDF - ResearchGate, accessed February 2, 2026, https://www.researchgate.net/publication/399897785_Multi-Attribute_Decision-Making_Models
- Multi-Criteria Decision Making Using TOPSIS Method: An Application in the Selection of Future Communication Solutions for Electrical Distribution Substations | Request PDF - ResearchGate, accessed February 2, 2026, https://www.researchgate.net/publication/365383698_Multi-Criteria_Decision_Making_Using_TOPSIS_Method_An_Application_in_the_Selection_of_Future_Communication_Solutions_for_Electrical_Distribution_Substations
- (PDF) A dual hesitant fuzzy entropy-TOPSIS framework for multi-criteria evaluation of medical E-learning systems - ResearchGate, accessed February 2, 2026, https://www.researchgate.net/publication/397767276_A_dual_hesitant_fuzzy_entropy-TOPSIS_framework_for_multi-criteria_evaluation_of_medical_E-learning_systems
- (PDF) Conceptual framework for potential implementations of multi criteria decision making (MCDM) methods for design quality assessment - ResearchGate, accessed February 2, 2026, https://www.researchgate.net/publication/254908669_Conceptual_framework_for_potential_implementations_of_multi_criteria_decision_making_MCDM_methods_for_design_quality_assessment
- Multi-Criteria Decision Making: A Systematic Review | PDF - Scribd, accessed February 2, 2026, https://www.scribd.com/document/897047513/s2
- Multi-criteria decision analysis for geothermal energy: A comparison between the ELECTRE III and the PROMETHEE II methods | Request PDF - ResearchGate, accessed February 2, 2026, https://www.researchgate.net/publication/273959422_Multi-criteria_decision_analysis_for_geothermal_energy_A_comparison_between_the_ELECTRE_III_and_the_PROMETHEE_II_methods
- One for All: A General Framework of LLMs-based Multi-Criteria Decision Making on Human Expert Level - arXiv, accessed February 2, 2026, https://arxiv.org/html/2502.15778v1
- Applications of Multi-Criteria Decision Making in Information Systems for Strategic and Operational Decisions - ResearchGate, accessed February 2, 2026, https://www.researchgate.net/publication/392158062_Applications_of_Multi-Criteria_Decision_Making_in_Information_Systems_for_Strategic_and_Operational_Decisions
- Intelligent decision-making framework for selecting optimized substitution boxes in modern block cipher design - ResearchGate, accessed February 2, 2026, https://www.researchgate.net/publication/397843628_Intelligent_decision-making_framework_for_selecting_optimized_substitution_boxes_in_modern_block_cipher_design
- A Multi-Criteria Decision Making for Employee Selection Using SAW and Profile Matching | Request PDF - ResearchGate, accessed February 2, 2026, https://www.researchgate.net/publication/384193051_A_Multi-Criteria_Decision_Making_for_Employee_Selection_Using_SAW_and_Profile_Matching
- (PDF) A Review of Multi-Criteria Decision-Making Applications to Solve Energy Management Problems From 2010-2025: Current State and Future Research - ResearchGate, accessed February 2, 2026, https://www.researchgate.net/publication/388347451_A_Review_of_Multi-Criteria_Decision-Making_Applications_to_Solve_Energy_Management_Problems_From_2010-2025_Current_State_and_Future_Research