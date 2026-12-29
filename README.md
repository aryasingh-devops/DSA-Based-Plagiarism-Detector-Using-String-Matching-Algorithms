# 🔍 Plagiarism Detector Using String Matching Algorithms

---

## 📖 Overview

TextMatch is a local, browser-based plagiarism screening demo. It compares a submitted text with a small reference collection and reports a transparent similarity score, matching sources, algorithm metrics, and exact-overlap evidence. The application uses Python's standard library for both its HTTP API and static web server; no third-party packages or cloud services are required.

The score is an indicator of textual similarity, not a finding of plagiarism or intent. A human reviewer must consider attribution, quotations, common terminology, and context.

---

## 📸 Output Screenshots

![alt text](<Screenshot 2026-12-28 230802.png>)
![alt text](<Screenshot 2026-12-28 230827.png>)

---

## 🎥 Demo Video

https://youtu.be/bRN9uHFUMLQ?si=McYUC2WbHhezAAkB

---

## 🎯 Problem Statement

Manual comparison is slow, and a single exact-string search misses text that has been lightly edited or reordered. This project demonstrates a multi-signal pipeline that can identify exact spans and surface near-duplicate candidates while keeping evidence inspectable.

---

## 💼 Industry Relevance

Universities, publishers, content teams, and code-review platforms screen documents for overlap. A practical system needs efficient candidate retrieval, explainable evidence, and a human review step. This project is an educational prototype; it is not production-ready for large corpora, high-stakes decisions, or sensitive submissions.

---

## ⚙️ Tech Stack

- Python 3.10 or later (standard library only)
- `http.server` for the local JSON API and static-file server
- HTML, CSS, and vanilla JavaScript for the browser dashboard
- `unittest` for focused algorithm and analysis tests

No Flutter SDK, JavaScript package manager, extensions, or additional Python packages are needed.

---

## 📄 Dataset

The bundled in-memory demo collection has three short, synthetic reference documents covering urban climate planning, renewable energy, and digital learning. The default browser example is a passage copied from the urban planning reference. Use **Original text** in the dashboard to try a more loosely related sample.

Documents added through `POST /api/index` live only in process memory and are cleared when the server stops. Do not send sensitive submissions to a shared or publicly exposed server.

---

## 🏛️ Architecture

```text
Browser dashboard (HTML/CSS/JavaScript)
                 |
                 | same-origin JSON requests
                 v
Local Python HTTP server (app.py)
       |                       |
  /api/analyze             /api/index
       |                       |
       +---- detector.py -----+
             normalize text
             KMP + Rabin–Karp exact spans
             token shingles + winnowing
             MinHash signatures + LSH shortlist signal
             TF-IDF cosine + shingle Jaccard
             weighted similarity score + evidence
```

The analysis scores every in-memory document so an LSH miss cannot hide a potential source in this small demo collection. LSH candidate membership is included in the response as a retrieval signal. Exact overlap, winnowing overlap, TF-IDF cosine, and four-word-shingle Jaccard are combined with weights of 0.40, 0.25, 0.20, and 0.15, respectively. Matches under 50 normalized characters are not reported as exact evidence.

---

## 👩‍💻 Installation

1. Install Python 3.10 or later.
2. Open a terminal in the project folder:

   ```powershell
   cd "C:\Users\ARYA SINGH\OneDrive\Desktop\DSA-Based Plagiarism Detector Using String Matching Algorithms"
   ```

3. Start the server:

   ```powershell
   py app.py
   ```

   If `py` is not available, use `python app.py`.

4. Open [http://127.0.0.1:8765](http://127.0.0.1:8765) in a browser. Stop the server with `Ctrl+C`.

---

## 🧩 Usage

- Paste text into the submission area and select **Analyze submission**.
- Use **Copied passage** or **Original text** to load a built-in example.
- Review the highest match, the individual metric breakdown, and any exact-overlap evidence. Low or zero scores do not prove that a document is original.
- The local API also supports:
  - `GET /api/health` — server readiness.
  - `GET /api/documents` — reference document IDs and titles.
  - `POST /api/analyze` — JSON body `{ "text": "...", "top_k": 5 }`.
  - `POST /api/index` — JSON body `{ "doc_id": "my-source", "title": "My source", "text": "..." }`. Added documents are in-memory only.

Text inputs are limited to 100,000 characters and JSON request bodies to 1 MB. The server binds to `127.0.0.1` by default.

---

## 🚀 Results

The initial dashboard example is an exact passage from **Climate Change and Urban Planning**. In the verified local run it returned that source as the top match with an 82/100 combined score, 100% exact coverage, and matching evidence. The other signals compare the submission with the full reference document, so their overlap can be lower than the exact-coverage value. Scores for other inputs vary with the text and current sample collection. The dashboard displays an overall 0–100 similarity score, top candidate documents, exact coverage, winnowing overlap, TF-IDF cosine, Jaccard similarity, and LSH candidate count.

No independent labeled benchmark dataset is included, so the scores are demonstration results—not calibrated plagiarism probabilities, accuracy claims, or recommended institutional thresholds.

---

## 🎓 Learning Outcomes

- Implement and test Knuth–Morris–Pratt and rolling-hash Rabin–Karp matching.
- Build token shingles, winnowing fingerprints, deterministic MinHash signatures, and LSH buckets.
- Compare text with TF-IDF cosine and Jaccard similarity.
- Combine interpretable signals and expose matching evidence through a JSON API.
- Build an accessible browser UI and handle input validation and local-only data responsibly.

---

## 🛠️ Tests

Run the focused tests with:

```powershell
py -m unittest discover -s tests -v
```
