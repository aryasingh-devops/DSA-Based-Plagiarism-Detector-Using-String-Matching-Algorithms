const copiedSample = "Cities can reduce their climate impact by improving public transportation, expanding energy efficient buildings, and protecting urban green spaces. These measures lower emissions while making neighborhoods healthier and more resilient.";
const originalSample = "A city can make daily life healthier by connecting neighborhoods with dependable buses and trains. Well-designed parks give residents places to gather, while efficient homes use less energy. Local planners can track these improvements over time.";

const submission = document.querySelector("#submission");
const analyzeButton = document.querySelector("#analyze-button");
const statusMessage = document.querySelector("#status-message");
const resultsSection = document.querySelector("#results-section");
const candidateList = document.querySelector("#candidate-list");

function updateWordCount() {
  const words = submission.value.trim().split(/\s+/).filter(Boolean).length;
  document.querySelector("#word-count").textContent = `${words} ${words === 1 ? "word" : "words"}`;
}

function makeMetric(label, value) {
  const chip = document.createElement("span");
  chip.className = "metric-chip";
  chip.textContent = `${label} ${Math.round(value * 100)}%`;
  return chip;
}

function renderCandidate(candidate) {
  const card = document.createElement("article");
  card.className = "candidate-card";

  const top = document.createElement("div");
  top.className = "candidate-top";
  const titleGroup = document.createElement("div");
  const title = document.createElement("h3");
  title.className = "candidate-title";
  title.textContent = candidate.title;
  const id = document.createElement("span");
  id.className = "candidate-id";
  id.textContent = candidate.doc_id;
  titleGroup.append(title, id);

  const score = document.createElement("div");
  score.className = "candidate-score";
  score.append(document.createTextNode(String(candidate.score)));
  const scoreDenominator = document.createElement("small");
  scoreDenominator.textContent = " / 100";
  score.append(scoreDenominator);
  top.append(titleGroup, score);

  const meter = document.createElement("div");
  meter.className = "meter";
  meter.setAttribute("role", "progressbar");
  meter.setAttribute("aria-label", `${candidate.title} similarity`);
  meter.setAttribute("aria-valuemin", "0");
  meter.setAttribute("aria-valuemax", "100");
  meter.setAttribute("aria-valuenow", String(candidate.score));
  const meterFill = document.createElement("span");
  meterFill.style.width = `${candidate.score}%`;
  meter.append(meterFill);

  const metrics = document.createElement("div");
  metrics.className = "metrics";
  metrics.append(
    makeMetric("Exact", candidate.exact_coverage),
    makeMetric("Winnowing", candidate.winnow_overlap),
    makeMetric("TF-IDF", candidate.tfidf),
    makeMetric("Jaccard", candidate.jaccard),
  );
  card.append(top, meter, metrics);

  if (candidate.evidence.length) {
    const evidence = document.createElement("blockquote");
    evidence.className = "evidence";
    const label = document.createElement("span");
    label.className = "evidence-label";
    label.textContent = "MATCHED TEXT";
    const quote = document.createElement("span");
    quote.textContent = `“${candidate.evidence[0]}”`;
    evidence.append(label, quote);
    card.append(evidence);
  }
  return card;
}

function renderResults(result) {
  const candidates = result.candidates;
  document.querySelector("#overall-score").textContent = String(result.overall);
  document.querySelector("#lsh-count").textContent = String(result.lsh_candidate_count);
  const scoreRing = document.querySelector("#score-ring");
  scoreRing.style.borderTopColor = result.overall >= 65 ? "#bb7551" : "#27765d";

  if (!candidates.length) {
    document.querySelector("#overall-label").textContent = "No reference documents";
    document.querySelector("#overall-description").textContent = "Add documents to the in-memory collection, then analyze again.";
    candidateList.replaceChildren();
    const empty = document.createElement("div");
    empty.className = "empty-results";
    empty.textContent = "The collection is empty.";
    candidateList.append(empty);
    resultsSection.hidden = false;
    return;
  }

  const highest = candidates[0];
  document.querySelector("#overall-label").textContent = highest.title;
  document.querySelector("#overall-description").textContent = result.overall >= 65
    ? "Strong overlap detected. Review the matched text and source."
    : result.overall >= 35
      ? "Some overlap found. Review the source and matching details."
      : "Low overlap with the current reference collection.";
  candidateList.replaceChildren(...candidates.map(renderCandidate));
  resultsSection.hidden = false;
}

async function analyzeSubmission() {
  statusMessage.textContent = "";
  analyzeButton.disabled = true;
  analyzeButton.querySelector("span:first-child").textContent = "Analyzing...";
  try {
    const response = await fetch("/api/analyze", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text: submission.value, top_k: 5 }),
    });
    const result = await response.json();
    if (!response.ok) throw new Error(result.error || "Analysis failed.");
    renderResults(result);
  } catch (error) {
    statusMessage.textContent = error.message || "Unable to reach the local analysis service.";
  } finally {
    analyzeButton.disabled = false;
    analyzeButton.querySelector("span:first-child").textContent = "Analyze submission";
  }
}

submission.addEventListener("input", updateWordCount);
analyzeButton.addEventListener("click", analyzeSubmission);
document.querySelectorAll(".sample-button").forEach((button) => {
  button.addEventListener("click", () => {
    submission.value = button.dataset.sample === "copied" ? copiedSample : originalSample;
    updateWordCount();
    analyzeSubmission();
  });
});

async function loadCollectionSize() {
  try {
    const response = await fetch("/api/documents");
    if (!response.ok) throw new Error("Unable to load reference collection.");
    const documents = await response.json();
    document.querySelector("#collection-count").textContent =
      `${documents.length} reference ${documents.length === 1 ? "document" : "documents"}`;
  } catch (error) {
    statusMessage.textContent = error.message;
  }
}

submission.value = copiedSample;
updateWordCount();
loadCollectionSize().then(analyzeSubmission);
