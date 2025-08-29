(() => {
  // Content extraction logic
  chrome.runtime.onMessage.addListener((request, sender, sendResponse) => {
    if (request.action === "extractContent") {
      const content = extractPageContent();
      sendResponse({ content });
    }
    return true;
  });

  function extractPageContent() {
    // Smart content extraction
    const strategies = [
      extractArticleContent,
      extractMainContent,
      extractBySelectors,
      extractAllText,
    ];

    for (const strategy of strategies) {
      const content = strategy();
      if (content && content.length > 100) {
        return cleanContent(content);
      }
    }

    return cleanContent(document.body.innerText);
  }

  function extractArticleContent() {
    // Try to find article or main content
    const article = document.querySelector('article, [role="main"], main');
    return article ? article.innerText : null;
  }

  function extractMainContent() {
    // Look for common content containers
    const selectors = [
      ".post-content",
      ".entry-content",
      ".content-body",
      ".article-body",
      ".story-body",
      ".markdown-body",
      "#content",
      "#main-content",
      ".main-content",
    ];

    for (const selector of selectors) {
      const element = document.querySelector(selector);
      if (element) {
        return element.innerText;
      }
    }
    return null;
  }

  function extractBySelectors() {
    // Remove unwanted elements first
    const unwanted = [
      "script",
      "style",
      "nav",
      "header",
      "footer",
      "aside",
      ".sidebar",
      ".advertisement",
    ];
    unwanted.forEach((selector) => {
      document.querySelectorAll(selector).forEach((el) => el.remove());
    });

    // Get all paragraphs and headings
    const elements = document.querySelectorAll(
      "p, h1, h2, h3, h4, h5, h6, li, blockquote, pre"
    );
    const texts = Array.from(elements)
      .map((el) => el.innerText.trim())
      .filter((t) => t.length > 20);

    return texts.join("\n\n");
  }

  function extractAllText() {
    return document.body.innerText;
  }

  function cleanContent(content) {
    return content
      .replace(/\s+/g, " ")
      .replace(/\n{3,}/g, "\n\n")
      .trim();
  }
})();
