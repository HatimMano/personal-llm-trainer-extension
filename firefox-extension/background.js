chrome.runtime.onInstalled.addListener(() => {
  console.log("Personal LLM Trainer extension installed");

  // Set default values
  chrome.storage.local.set({
    history: [],
    currentModel: {
      version: "v1.0.0",
      accuracy: 0,
      timestamp: new Date().toISOString(),
    },
  });
});

// Listen for messages from content script
chrome.runtime.onMessage.addListener((request, sender, sendResponse) => {
  if (request.action === "logError") {
    console.error("Content script error:", request.error);
  }
  return true;
});
