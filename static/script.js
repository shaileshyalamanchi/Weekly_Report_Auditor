/**
 * script.js
 * Handles file selection, upload, and rendering of the audit result
 * for the Weekly Report Auditor frontend.
 */

const uploadBox = document.getElementById("upload-box");
const fileInput = document.getElementById("file-input");
const uploadPlaceholder = document.getElementById("upload-placeholder");
const fileSelected = document.getElementById("file-selected");
const fileNameEl = document.getElementById("file-name");
const auditBtn = document.getElementById("audit-btn");
const errorAlert = document.getElementById("error-alert");
const loadingEl = document.getElementById("loading");
const resultCard = document.getElementById("result-card");

let selectedFile = null;

// Click anywhere on the box to open the file picker.
uploadBox.addEventListener("click", () => fileInput.click());

// Drag-and-drop support.
uploadBox.addEventListener("dragover", (e) => {
  e.preventDefault();
  uploadBox.classList.add("dragover");
});
uploadBox.addEventListener("dragleave", () => {
  uploadBox.classList.remove("dragover");
});
uploadBox.addEventListener("drop", (e) => {
  e.preventDefault();
  uploadBox.classList.remove("dragover");
  if (e.dataTransfer.files.length) {
    handleFileSelection(e.dataTransfer.files[0]);
  }
});

fileInput.addEventListener("change", () => {
  if (fileInput.files.length) {
    handleFileSelection(fileInput.files[0]);
  }
});

function handleFileSelection(file) {
  const allowedExtensions = [".pdf", ".docx", ".txt"];
  const ext = "." + file.name.split(".").pop().toLowerCase();

  if (!allowedExtensions.includes(ext)) {
    showError("Unsupported file type. Please upload a PDF, DOCX, or TXT file.");
    return;
  }

  selectedFile = file;
  fileNameEl.textContent = file.name;
  uploadPlaceholder.classList.add("d-none");
  fileSelected.classList.remove("d-none");
  auditBtn.disabled = false;
  hideError();
}

auditBtn.addEventListener("click", async () => {
  if (!selectedFile) return;

  hideError();
  resultCard.classList.add("d-none");
  loadingEl.classList.remove("d-none");
  auditBtn.disabled = true;

  const formData = new FormData();
  formData.append("file", selectedFile);

  try {
    const response = await fetch("/audit", {
      method: "POST",
      body: formData,
    });

    const data = await response.json();

    if (!response.ok) {
      throw new Error(data.detail || "Something went wrong while auditing the report.");
    }

    renderResult(data);
  } catch (err) {
    showError(err.message);
  } finally {
    loadingEl.classList.add("d-none");
    auditBtn.disabled = false;
  }
});

function renderResult(data) {
  const scoreBadge = document.getElementById("score-badge");
  scoreBadge.textContent = `${data.score} / 10`;
  scoreBadge.className = "badge fs-6 " + scoreBadgeClass(data.score);

  document.getElementById("doc-score-text").textContent = data.documentation_score;
  document.getElementById("work-score-text").textContent = data.work_score;

  document.getElementById("result-summary").textContent = data.summary || "No summary provided.";

  fillList("result-completed", data.completed_work);
  fillList("result-pending", data.pending_work);
  fillList("result-blockers", data.blockers);
  fillList("result-achievements", data.achievements);

  resultCard.classList.remove("d-none");
  resultCard.scrollIntoView({ behavior: "smooth", block: "start" });
}

function fillList(elementId, items) {
  const ul = document.getElementById(elementId);
  ul.innerHTML = "";
  (items || []).forEach((item) => {
    const li = document.createElement("li");
    li.textContent = item;
    ul.appendChild(li);
  });
}

function scoreBadgeClass(score) {
  if (score >= 7) return "badge-score-high";
  if (score >= 4) return "badge-score-mid";
  return "badge-score-low";
}

function showError(message) {
  errorAlert.textContent = message;
  errorAlert.classList.remove("d-none");
}

function hideError() {
  errorAlert.classList.add("d-none");
  errorAlert.textContent = "";
}
