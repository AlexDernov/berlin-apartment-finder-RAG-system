# 🧠 User Query Understanding for Recommender System

## 🎯 Goal

The objective of this project is to identify and evaluate NLP/ML techniques that can interpret natural language user queries and convert them into **structured parameters** usable by a recommender system.

## 📥 Input Format (User Query)
```
"Looking for a furnished 3-room apartment near a subway in Berlin, around 1000 euros, ideally with a backyard and in a green area"
```

## 📤 Desired Output Format (JSON)
```json
[
  { "priority": 1, "parameter": "furnishing", "value": "furnished", "operator": "==" },
  { "priority": 2, "parameter": "room_requirement", "value": 3, "operator": ">=" },
  { "priority": 3, "parameter": "location_proximity", "value": "subway", "operator": null },
  { "priority": 4, "parameter": "city_filter", "value": "berlin", "operator": "==" },
  { "priority": 5, "parameter": "price_constraint", "value": 1000, "operator": "<=" },
  { "priority": 6, "parameter": "feature_request", "value": "backyard", "operator": null },
  { "priority": 7, "parameter": "environment_preference", "value": "green", "operator": null }
]
```

---

## 🧪 Techniques Explored

This project explored five primary approaches to understand user intent and extract structured data:

### 1. **Keyword Extraction (spaCy, NLTK)**

**How it works:**

- Uses NLP tools to extract nouns, named entities, and key phrases.
- Identifies important tokens using POS tagging or frequency-based methods.

**Pros:**

- Very fast and simple to set up.
- No training required.

**Cons:**

- Low accuracy for complex queries.
- Poor handling of synonyms and paraphrasing.
- Not context-aware.

**How it was tested:**

- Compared keyword outputs using `spaCy` and `NLTK` on sample queries.
- Evaluated coverage of expected parameter values.

---

### 2. **Intent Classification (Traditional ML or Transformers)**

**How it works:**

- Classifies queries into predefined "intent" categories.
- Used models like Scikit-learn (SVM, Logistic Regression) and HuggingFace transformers (BART, FLAN-T5).

**Pros:**

- Structured, label-driven approach.
- Transformers handle paraphrasing well.

**Cons:**

- Requires labeled training data.
- Difficult to update when intents evolve.

**How it was tested:**

- Created example intents and trained classifiers.
- Traditional ML is tested with logistic regression model.
- Also tried transformer based zero-shot classification using `facebook/bart-large-mnli` and transformer based google/flan-t5-small model to generates class label(from Hugging Face).

---

### 3. **Named Entity Recognition (NER - spaCy, HuggingFace)**

**How it works:**

- Uses pre-trained models to detect entities like numbers, places, and descriptive terms.
- Mapped extracted entities to predefined parameters.

**Pros:**

- Effective at extracting values (e.g., numbers, cities).
- Easy to run with existing libraries.

**Cons:**

- Doesn’t capture full intent (e.g., operator or priority).
- Needs additional logic to map entities to parameters.

**How it was tested:**

- Used HuggingFace model `dslim/bert-base-NER` and spaCy's en_core_web_md.
- Mapped NER tags to structured JSON.

---

### 4. **Embeddings + Semantic Similarity (SBERT, OpenAI)**

**How it works:**

- Convert query and template phrases into vector embeddings.
- Use cosine similarity to match user phrases to known intents.
- Extract values using regex or keyword search.

**Pros:**

- High semantic understanding.
- Can handle paraphrasing and synonyms.
- SBERT is local and free; OpenAI is more powerful but paid.

**Cons:**

- Needs predefined template examples.
- Some manual post-processing (regex or keywords) still needed.

**How it was tested:**

- Used `sentence-transformers/all-MiniLM-L6-v2` and `text-embedding-ada-002`.
- Matched user queries to templates, then extracted values using Python rules.

---

### 5. **LLM Prompt Engineering (Few-shot → JSON)**

**How it works:**

- Uses LLMs (e.g., GPT-4) with crafted examples to output structured JSON.
- Few-shot prompts explain the task and give input/output pairs.

**Pros:**

- Best performance on real-world language.
- No templates or training needed.
- Easily adaptable.

**Cons:**

- API cost and latency.
- Less transparent or controllable than rule-based systems.

**How it was tested:**

- Created a prompt with 2–3 few-shot examples.
- Asked GPT-4 to convert user query into structured JSON.
- Verified output matches recommender system format.

---

# **📊 Evaluation Table: Approaches for User Query Understanding**

## 🔬 Evaluation of Approaches for User Query Understanding

| Approach                              | Accuracy 🧠             | Complexity ⚙️         | Scalability 📈         | Cost 💸                 | Notes / Trade-offs                                                                 |
|---------------------------------------|--------------------------|------------------------|------------------------|-------------------------|-------------------------------------------------------------------------------------|
| **1. Keyword Extraction (spaCy/NLTK)**| ❌ Low                   | ✅ Very Low             | ✅ High                 | ✅ Free                 | Too brittle for varied natural language. Doesn’t generalize well.                   |
| **2. Intent Classification (ML/Transformers)** | ⚠️ Medium             | ⚠️ Medium to High      | ✅ Scales well          | ⚠️ Free (ML), 💸 (HF APIs) | Requires labeled data. Good if intent is limited and well defined.                |
| **3. NER (spaCy/HuggingFace)**       | ✅ Medium-High           | ⚠️ Medium               | ✅ Scales well          | ✅ Free (spaCy), 💸 (HF)  | Good for extracting values, but needs mapping + extra logic to build full JSON.     |
| **4. Embedding + Template Matching** | ✅ High (with fallback)  | ⚠️ Medium               | ✅ Scales well (OpenAI) | ✅ Free (SBERT) / 💸 (OpenAI) | Semantic understanding + rule-based extraction. Good hybrid approach.             |
| **5. LLM Prompt Engineering**        | 🏆 ✅ Very High          | ✅ Low                  | ⚠️ Depends on provider  | 💸 Cost per token        | Most accurate and flexible. Best for prototype. May be slower + cost per query.    |

---

## 🏁 Recommendation for Prototype Testing

| Technique                        | Should Test in Prototype? | Why                                                                 |
|----------------------------------|----------------------------|----------------------------------------------------------------------|
| **LLM Prompt Engineering**       | ✅ Yes                     | Easiest to implement, very accurate, great at understanding varied queries |
| **SBERT/OpenAI + Regex Hybrid**  | ✅ Yes                     | Transparent, modular, easier to control or debug                    |
| Traditional ML Classifier        | ❌ No                      | Requires labeled data and tuning. Not worth complexity for early stage |
| NER Models Only                  | ❌ No                      | Good for extraction, but doesn’t fully handle intent or priority    |
| Keyword Matching Only            | ❌ No                      | Too brittle and fails with natural phrasing                         |


# **🧩 Conclusion**

For the prototype phase, it’s crucial to **maximize understanding and adaptability** while keeping setup simple.  
Hence:

- **LLM Prompt Engineering** → best for immediate, accurate JSON generation.  
- **SBERT/OpenAI Embeddings Hybrid** → best as a controllable, cost‑efficient backup or secondary option.

Other methods (Keyword, Intent Classifier, NER) can be revisited later once the system collects more real user data for fine‑tuning and automation.

# **📦 Next Steps**

- ✅ Build prototype using LLM Prompt Engineering.
- 🧪 Compare performance and cost with SBERT+regex pipeline.
- 🧠 Optionally combine both into a hybrid (e.g., SBERT for fast routing, GPT for fallback).

# Google Colab Link

https://colab.research.google.com/drive/1EUHFHgiEBMWKboT93iQZTo4mTKS-WToT?usp=sharing