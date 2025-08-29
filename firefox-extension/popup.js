let isProcessing = false;

document.addEventListener("DOMContentLoaded", async () => {
  const injectBtn = document.getElementById("injectBtn");
  const statusDiv = document.getElementById("status");
  const historyList = document.getElementById("historyList");
  const rollbackBtn = document.getElementById("rollbackBtn");

  // Load history from storage
  const { history = [], currentModel = {} } = await chrome.storage.local.get([
    "history",
    "currentModel",
  ]);

  // Update UI with current model info
  if (currentModel.version) {
    document.getElementById("modelVersion").textContent = currentModel.version;
    document.getElementById("modelAccuracy").textContent = `${
      currentModel.accuracy || 0
    }%`;
  }

  // Display history
  updateHistory(history);

  injectBtn.addEventListener("click", async () => {
    if (isProcessing) return;

    isProcessing = true;
    injectBtn.disabled = true;
    showStatus("Processing page content...", "processing");

    try {
      // Get current tab
      const [tab] = await chrome.tabs.query({
        active: true,
        currentWindow: true,
      });

      // Send message to content script to extract page content
      const response = await chrome.tabs.sendMessage(tab.id, {
        action: "extractContent",
      });

      if (response && response.content) {
        // Send to backend
        const result = await sendToBackend(
          response.content,
          tab.url,
          tab.title
        );

        if (result.success) {
          showStatus("✅ Content injected successfully!", "success");

          // Update history
          const newHistory = [
            {
              url: tab.url,
              title: tab.title,
              timestamp: new Date().toISOString(),
              tokensExtracted: result.tokensExtracted || 0,
              modelVersion: result.newModelVersion,
            },
            ...history.slice(0, 9),
          ];

          await chrome.storage.local.set({
            history: newHistory,
            currentModel: {
              version: result.newModelVersion,
              accuracy: result.newAccuracy,
              timestamp: new Date().toISOString(),
            },
          });

          updateHistory(newHistory);

          // Update model info
          document.getElementById("modelVersion").textContent =
            result.newModelVersion;
          document.getElementById(
            "modelAccuracy"
          ).textContent = `${result.newAccuracy}%`;
        } else {
          showStatus("❌ Failed to process content", "error");
        }
      }
    } catch (error) {
      console.error("Error:", error);
      showStatus("❌ Error: " + error.message, "error");
    } finally {
      isProcessing = false;
      injectBtn.disabled = false;
      setTimeout(() => hideStatus(), 5000);
    }
  });

  rollbackBtn.addEventListener("click", async () => {
    if (
      confirm(
        "Are you sure you want to rollback to the previous model version?"
      )
    ) {
      try {
        const result = await rollbackModel();
        if (result.success) {
          showStatus("✅ Model rolled back successfully", "success");
          document.getElementById("modelVersion").textContent = result.version;
          document.getElementById(
            "modelAccuracy"
          ).textContent = `${result.accuracy}%`;
        }
      } catch (error) {
        showStatus("❌ Rollback failed", "error");
      }
    }
  });
});

function showStatus(message, type) {
  const statusDiv = document.getElementById("status");
  statusDiv.textContent = message;
  statusDiv.className = `status ${type}`;
  statusDiv.style.display = "block";
}

function hideStatus() {
  document.getElementById("status").style.display = "none";
}

function updateHistory(history) {
  const historyList = document.getElementById("historyList");
  historyList.innerHTML = history
    .slice(0, 5)
    .map(
      (item) => `
    <div class="history-item">
      <strong>${truncate(item.title, 30)}</strong><br>
      <small>${new Date(item.timestamp).toLocaleString()}</small><br>
      <small>Tokens: ${item.tokensExtracted} | Model: ${
        item.modelVersion
      }</small>
    </div>
  `
    )
    .join("");
}

function truncate(str, len) {
  return str.length > len ? str.substring(0, len) + "..." : str;
}

async function sendToBackend(content, url, title) {
  const API_ENDPOINT = "http://localhost:8000/api/inject"; // Changed from https://your-backend.com

  const response = await fetch(API_ENDPOINT, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${await getAuthToken()}`,
    },
    body: JSON.stringify({
      content,
      url,
      title,
      timestamp: new Date().toISOString(),
      metadata: {
        contentType: detectContentType(content),
        language: detectLanguage(content),
      },
    }),
  });

  if (!response.ok) {
    throw new Error(`HTTP error! status: ${response.status}`);
  }

  return await response.json();
}

async function rollbackModel() {
  const API_ENDPOINT = "http://localhost:8000/api/model/rollback"; // Changed from https://your-backend.com

  const response = await fetch(API_ENDPOINT, {
    method: "POST",
    headers: {
      Authorization: `Bearer ${await getAuthToken()}`,
    },
  });

  return await response.json();
}

async function getAuthToken() {
  // In production, implement proper auth
  const { authToken } = await chrome.storage.local.get("authToken");
  return authToken || "demo-token";
}

function detectContentType(content) {
  // Simple heuristic for content type detection
  if (
    content.includes("```") ||
    content.includes("function") ||
    content.includes("class")
  ) {
    return "code";
  } else if (content.includes("# ") || content.includes("## ")) {
    return "tutorial";
  }
  return "article";
}

function detectLanguage(content) {
  // Simple language detection (use a proper library in production)
  const frenchWords = ["le", "la", "les", "un", "une", "et", "est", "pour"];
  const englishWords = ["the", "is", "are", "and", "for", "with", "this"];

  const contentLower = content.toLowerCase();
  const frenchCount = frenchWords.filter((w) =>
    contentLower.includes(` ${w} `)
  ).length;
  const englishCount = englishWords.filter((w) =>
    contentLower.includes(` ${w} `)
  ).length;

  return frenchCount > englishCount ? "fr" : "en";
}
