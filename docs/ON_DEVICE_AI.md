# On-device AI assist

SNPro can optionally use the AI model that is already built into your browser.
There is no API key, no server call, and no cost.

## How it works

- `app/static/js/ai-assist.js` detects the browser's built-in Language Model API
  (`LanguageModel`, or the older `ai.languageModel`).
- Fields opt in with `data-ai-assist="clean,speak,shorten,title"`.
- If the browser has no model, **no UI is added** - the tool looks and behaves
  exactly as before.
- The model session is only created when you click an action, and the text is
  processed locally. Nothing is uploaded.

## Where it is available in SNPro

| Tool / page | Field | Actions |
|---|---|---|
| Text to Speech | text | Make it speakable, Clean up, Shorten |
| QR Code Generator | text or URL | Clean up |
| Auto-Edit Video | title text | Suggest a title, Clean up |
| Images to Video | narration script | Make it speakable, Clean up, Shorten |
| Combine to PDF | header / footer text | Clean up |
| Any job result that returns text (e.g. transcripts, subtitles) | result box | Clean up, Shorten |

## Browser and device requirements

This is a browser capability, not something SNPro ships. At the time of
writing, Chrome's built-in AI (Gemini Nano) requires:

- A recent desktop Chrome (the Language Model API is available from Chrome 138+).
- Supported desktop platforms (Windows 10/11, macOS 13+, Linux, Chromebook Plus).
- Enough hardware: roughly 4 GB+ of VRAM, or 16 GB+ of system RAM, and about
  22 GB of free disk space for the model.
- An unmetered connection for the one-time model download, and a normal
  (non-Incognito) window.

Requirements change over time - see
<https://developer.chrome.com/docs/ai/built-in-apis> for the current list.
Other browsers may expose a similar API in the future; the code uses the
standard shape and degrades silently if it is missing.

## Checking your browser

Open the page and look for the **On-device AI** bar under a supported field.
If it is not there, your browser/device does not expose a usable model and the
tools work as usual. You can also check in the console:

```js
await LanguageModel.availability() // "available" | "downloadable" | "downloading" | "unavailable"
```
